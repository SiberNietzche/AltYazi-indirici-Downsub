package org.cybergah.altyazi;

import android.app.ActivityManager;
import android.content.Context;
import android.media.AudioFormat;
import android.media.MediaCodec;
import android.media.MediaExtractor;
import android.media.MediaFormat;

import java.io.BufferedOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

/**
 * Sesten altyazı: videonun sesini Android'in çözücüsüyle açar, whisper.cpp ile yazıya döker.
 * Python motoru (altyazi/speech.py) çağırır; aynı anda tek iş çalışır.
 */
public final class SpeechEngine {
    private static final int RATE = 16000;
    private static final long WAIT_US = 10_000;

    private static Context context;
    private static boolean loaded;
    private static volatile boolean cancelled;
    private static volatile long totalMillis;

    private SpeechEngine() {}

    private static native void loadBackends(String folder);
    private static native void setCancelled(boolean value);
    private static native byte[] transcribeFile(String model, String pcm, String language, int threads);
    public static native long doneMillis();

    static void init(Context application) {
        context = application;
        try {
            System.loadLibrary("altyazi_speech");
            loadBackends(application.getApplicationInfo().nativeLibraryDir);
            loaded = true;
        } catch (UnsatisfiedLinkError error) {
            loaded = false;
        }
    }

    public static boolean available() {
        return loaded;
    }

    /** Cihazın toplam belleği (bayt); önerilen model buna göre seçilir. */
    public static long memory() {
        ActivityManager.MemoryInfo info = new ActivityManager.MemoryInfo();
        ((ActivityManager) context.getSystemService(Context.ACTIVITY_SERVICE)).getMemoryInfo(info);
        return info.totalMem;
    }

    public static long totalMillis() {
        return totalMillis;
    }

    public static void prepare() {
        cancelled = false;
        totalMillis = 0;
        setCancelled(false);
    }

    public static void cancel() {
        cancelled = true;
        setCancelled(true);
    }

    /** İş sürerken ekran kapansa ya da başka uygulamaya geçilse bile Android'in durdurmaması için. */
    public static void keepAlive(boolean on) {
        if (on) SpeechService.start(context);
        else SpeechService.stop(context);
    }

    public static byte[] transcribe(String model, String audio, String language) throws IOException {
        File pcm = new File(audio + ".pcm");
        try {
            decode(audio, pcm);
            if (cancelled) return new byte[0];
            totalMillis = pcm.length() / 2 * 1000 / RATE;
            // Telefonlarda çekirdeklerin yaklaşık yarısı hızlıdır; yavaşları katmak işi uzatır.
            int threads = Math.max(1, Math.min(4, Runtime.getRuntime().availableProcessors() / 2));
            return transcribeFile(model, pcm.getPath(), language, threads);
        } finally {
            pcm.delete();
        }
    }

    /** Sesi 16 kHz, tek kanallı, 16 bit ham sese çevirip dosyaya yazar. */
    private static void decode(String source, File target) throws IOException {
        MediaExtractor extractor = new MediaExtractor();
        MediaCodec codec = null;
        try (OutputStream out = new BufferedOutputStream(new FileOutputStream(target), 1 << 16)) {
            extractor.setDataSource(source);
            MediaFormat format = null;
            for (int i = 0; i < extractor.getTrackCount(); i++) {
                MediaFormat candidate = extractor.getTrackFormat(i);
                String mime = candidate.getString(MediaFormat.KEY_MIME);
                if (mime != null && mime.startsWith("audio/")) {
                    extractor.selectTrack(i);
                    format = candidate;
                    break;
                }
            }
            if (format == null) throw new IOException("no audio track");
            codec = MediaCodec.createDecoderByType(format.getString(MediaFormat.KEY_MIME));
            codec.configure(format, null, null, 0);
            codec.start();
            Resampler resampler = new Resampler(out);
            resampler.format(format);
            MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
            boolean fed = false;
            while (!cancelled) {
                if (!fed) {
                    int index = codec.dequeueInputBuffer(WAIT_US);
                    if (index >= 0) {
                        int size = extractor.readSampleData(codec.getInputBuffer(index), 0);
                        if (size < 0) {
                            codec.queueInputBuffer(index, 0, 0, 0, MediaCodec.BUFFER_FLAG_END_OF_STREAM);
                            fed = true;
                        } else {
                            codec.queueInputBuffer(index, 0, size, extractor.getSampleTime(), 0);
                            extractor.advance();
                        }
                    }
                }
                int index = codec.dequeueOutputBuffer(info, WAIT_US);
                if (index == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                    resampler.format(codec.getOutputFormat());
                } else if (index >= 0) {
                    ByteBuffer data = codec.getOutputBuffer(index);
                    data.position(info.offset).limit(info.offset + info.size);
                    resampler.write(data.order(ByteOrder.nativeOrder()));
                    codec.releaseOutputBuffer(index, false);
                    if ((info.flags & MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0) {
                        resampler.finish();
                        break;
                    }
                }
            }
        } catch (IllegalArgumentException | IllegalStateException error) {
            throw new IOException("audio could not be decoded: " + error, error);
        } finally {
            if (codec != null) codec.release();
            extractor.release();
        }
    }

    /**
     * Kanalları birleştirir ve 16 kHz'e çevirir. Alçak geçiren süzgeç (pencereli sinc) gereklidir:
     * basit ortalama ince sesleri konuşmaya karıştırır ve tanımayı belirgin biçimde bozar.
     */
    private static final class Resampler {
        private static final int LOBES = 16;

        private final OutputStream out;
        private int rate;
        private int channels = 1;
        private boolean floats;
        private int half;          // Süzgecin bir yanındaki giriş örneği sayısı
        private int up;            // Çıkış zamanı: position + phase / up (giriş örneği)
        private int down;
        private int phase;
        private float[][] filters;
        private float[] input = new float[1 << 15];
        private int size;
        private int position;

        Resampler(OutputStream out) {
            this.out = out;
        }

        void format(MediaFormat format) throws IOException {
            channels = Math.max(1, format.getInteger(MediaFormat.KEY_CHANNEL_COUNT));
            floats = format.containsKey(MediaFormat.KEY_PCM_ENCODING)
                    && format.getInteger(MediaFormat.KEY_PCM_ENCODING) == AudioFormat.ENCODING_PCM_FLOAT;
            int next = format.getInteger(MediaFormat.KEY_SAMPLE_RATE);
            if (next == rate) return;
            if (rate != 0) finish();
            rate = next;
            int divisor = gcd(rate, RATE);
            up = RATE / divisor;
            down = rate / divisor;
            double cutoff = Math.min(1.0, (double) RATE / rate) * 0.94;
            half = (int) Math.ceil(LOBES / cutoff);
            filters = new float[up][2 * half + 1];
            for (int p = 0; p < up; p++) {
                double sum = 0;
                double[] taps = new double[2 * half + 1];
                for (int k = 0; k < taps.length; k++) {
                    double x = k - half - (double) p / up;
                    double angle = Math.PI * x * cutoff;
                    double sinc = Math.abs(angle) < 1e-9 ? 1 : Math.sin(angle) / angle;
                    taps[k] = sinc * (0.5 + 0.5 * Math.cos(Math.PI * x / (half + 1)));
                    sum += taps[k];
                }
                for (int k = 0; k < taps.length; k++) filters[p][k] = (float) (taps[k] / sum);
            }
            size = half;  // Başlangıçtan önceki sessizlik
            position = half;
            phase = 0;
            java.util.Arrays.fill(input, 0, half, 0f);
        }

        void write(ByteBuffer data) throws IOException {
            int frame = channels * (floats ? 4 : 2);
            while (data.remaining() >= frame) {
                float value = 0;
                for (int i = 0; i < channels; i++) value += floats ? data.getFloat() * 32767f : data.getShort();
                if (size == input.length) drain();
                input[size++] = value / channels;
            }
            drain();
        }

        /** Süzgecin sonda beklettiği örnekleri de yazar. */
        void finish() throws IOException {
            for (int i = 0; i < half; i++) {
                if (size == input.length) drain();
                input[size++] = 0;
            }
            drain();
        }

        private void drain() throws IOException {
            while (position + half < size) {
                float[] filter = filters[phase];
                float sum = 0;
                for (int k = 0, i = position - half; k < filter.length; k++, i++) sum += filter[k] * input[i];
                int sample = Math.max(-32768, Math.min(32767, Math.round(sum)));
                out.write(sample);
                out.write(sample >> 8);
                phase += down;
                position += phase / up;
                phase %= up;
            }
            // Artık gerekmeyen örnekler atılır
            int start = Math.min(position - half, size);
            System.arraycopy(input, start, input, 0, size - start);
            size -= start;
            position -= start;
        }

        private static int gcd(int a, int b) {
            return b == 0 ? a : gcd(b, a % b);
        }
    }
}
