// whisper.cpp ile ses tanıma. Girdi: 16 kHz, tek kanallı, 16 bit ham ses dosyası.
#include <jni.h>

#include <algorithm>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>

#include "ggml-backend.h"
#include "whisper.h"

namespace {

constexpr int kRate = WHISPER_SAMPLE_RATE;
constexpr size_t kChunk = 300 * kRate;  // Bellek dolmasın diye ses 5 dakikalık parçalarla işlenir
constexpr size_t kSearch = 20 * kRate;  // Parça, son 20 saniyedeki en sessiz yerden kesilir
constexpr size_t kWindow = kRate / 5;

std::atomic<bool> g_cancel{false};
std::atomic<int64_t> g_done{0};

std::string text(JNIEnv* env, jstring value) {
    const char* chars = env->GetStringUTFChars(value, nullptr);
    std::string result(chars ? chars : "");
    if (chars) env->ReleaseStringUTFChars(value, chars);
    return result;
}

// Sözcüğün ortasından bölmemek için parçanın sonundaki en sessiz pencerenin ortasını bulur.
size_t quiet_cut(const std::vector<float>& audio) {
    size_t best = audio.size();
    double lowest = -1;
    for (size_t at = audio.size() - kSearch; at + kWindow <= audio.size(); at += kWindow / 2) {
        double energy = 0;
        for (size_t i = at; i < at + kWindow; i++) energy += audio[i] * audio[i];
        if (lowest < 0 || energy < lowest) {
            lowest = energy;
            best = at + kWindow / 2;
        }
    }
    return best;
}

struct Progress {
    int64_t offset;
    int64_t length;
};

void fail(JNIEnv* env, const char* message) {
    env->ThrowNew(env->FindClass("java/io/IOException"), message);
}

}  // namespace

extern "C" JNIEXPORT void JNICALL
Java_org_cybergah_altyazi_SpeechEngine_loadBackends(JNIEnv* env, jclass, jstring folder) {
    ggml_backend_load_all_from_path(text(env, folder).c_str());
}

extern "C" JNIEXPORT void JNICALL
Java_org_cybergah_altyazi_SpeechEngine_setCancelled(JNIEnv*, jclass, jboolean value) {
    g_cancel = value;
    if (!value) g_done = 0;
}

extern "C" JNIEXPORT jlong JNICALL
Java_org_cybergah_altyazi_SpeechEngine_doneMillis(JNIEnv*, jclass) {
    return g_done;
}

// Sonuç UTF-8 metindir: ilk satır dil kodu, sonrakiler "başlangıç<TAB>bitiş<TAB>metin" (milisaniye).
extern "C" JNIEXPORT jbyteArray JNICALL
Java_org_cybergah_altyazi_SpeechEngine_transcribeFile(
    JNIEnv* env, jclass, jstring model, jstring pcm, jstring language, jint threads) {
    whisper_context_params context_params = whisper_context_default_params();
    context_params.use_gpu = false;
    whisper_context* context = whisper_init_from_file_with_params(text(env, model).c_str(), context_params);
    if (!context) {
        fail(env, "model could not be loaded");
        return nullptr;
    }
    FILE* file = fopen(text(env, pcm).c_str(), "rb");
    if (!file) {
        whisper_free(context);
        fail(env, "audio could not be opened");
        return nullptr;
    }

    std::string lang = text(env, language);
    std::string lines;
    std::vector<float> audio;
    std::vector<int16_t> buffer(kRate);
    int64_t offset = 0;  // audio'nun başladığı örnek
    bool ended = false, broken = false;
    while (!g_cancel) {
        while (!ended && audio.size() < kChunk) {
            size_t count = fread(buffer.data(), sizeof(int16_t), buffer.size(), file);
            for (size_t i = 0; i < count; i++) audio.push_back(buffer[i] / 32768.0f);
            ended = count < buffer.size();
        }
        if (audio.size() < static_cast<size_t>(kRate) / 10) break;
        size_t length = ended ? audio.size() : quiet_cut(audio);
        size_t rest = audio.size() - length;
        std::vector<float> next(audio.end() - rest, audio.end());
        audio.resize(length);
        // whisper.cpp bir saniyeden kısa sesi işlemez
        if (audio.size() < static_cast<size_t>(kRate) * 11 / 10) audio.resize(kRate * 11 / 10, 0.0f);

        Progress progress{offset * 1000 / kRate, static_cast<int64_t>(length) * 1000 / kRate};
        whisper_full_params params = whisper_full_default_params(WHISPER_SAMPLING_GREEDY);
        params.n_threads = threads;
        params.language = lang.empty() ? "auto" : lang.c_str();
        params.no_context = true;  // Müzikte aynı satırın durmadan yinelenmesini önler
        // Müziği "[MÜZİK]" diye işaretlemesi engellenirse model uydurma satırlar yineler; bu işaretler
        // speech.py'de ayıklanır.
        params.suppress_nst = false;
        params.token_timestamps = true;
        params.max_len = 84;
        params.split_on_word = true;
        params.print_progress = false;
        params.print_realtime = false;
        params.print_timestamps = false;
        params.progress_callback = [](whisper_context*, whisper_state*, int percent, void* data) {
            auto* p = static_cast<Progress*>(data);
            g_done = p->offset + p->length * std::min(percent, 100) / 100;
        };
        params.progress_callback_user_data = &progress;
        params.abort_callback = [](void*) { return g_cancel.load(); };
        if (whisper_full(context, params, audio.data(), static_cast<int>(audio.size())) != 0) {
            broken = true;
            break;
        }
        if (lang.empty()) {
            const char* found = whisper_lang_str(whisper_full_lang_id(context));
            if (found) lang = found;  // Sonraki parçalarda dil yeniden aranmaz
        }
        for (int i = 0; i < whisper_full_n_segments(context); i++) {
            std::string line = whisper_full_get_segment_text(context, i);
            std::replace_if(line.begin(), line.end(), [](char c) { return c == '\t' || c == '\n' || c == '\r'; }, ' ');
            int64_t start = progress.offset + whisper_full_get_segment_t0(context, i) * 10;
            int64_t end = progress.offset + whisper_full_get_segment_t1(context, i) * 10;
            lines += std::to_string(start) + "\t" + std::to_string(end) + "\t" + line + "\n";
        }
        offset += static_cast<int64_t>(length);
        g_done = offset * 1000 / kRate;
        audio = std::move(next);
        if (ended && audio.empty()) break;
    }
    fclose(file);
    whisper_free(context);
    if (broken && !g_cancel) {
        fail(env, "transcription failed");
        return nullptr;
    }
    std::string result = lang + "\n" + lines;
    jbyteArray bytes = env->NewByteArray(static_cast<jsize>(result.size()));
    if (bytes) env->SetByteArrayRegion(bytes, 0, static_cast<jsize>(result.size()), reinterpret_cast<const jbyte*>(result.data()));
    return bytes;
}
