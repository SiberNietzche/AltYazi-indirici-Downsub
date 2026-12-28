# Sesten altyazı: whisper.cpp (MIT) ve onu Java'ya bağlayan ince katman (speech.cpp).
# Kaynak depoda tutulmaz; derlemede sabit sürümü indirilir ve özeti doğrulanır.
cmake_minimum_required(VERSION 3.22)
project(altyazi_speech C CXX)

set(CMAKE_CXX_STANDARD 17)
set(BUILD_SHARED_LIBS ON CACHE BOOL "" FORCE)
set(WHISPER_BUILD_TESTS OFF CACHE BOOL "" FORCE)
set(WHISPER_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
set(WHISPER_BUILD_SERVER OFF CACHE BOOL "" FORCE)
set(GGML_NATIVE OFF CACHE BOOL "" FORCE)
set(GGML_OPENMP OFF CACHE BOOL "" FORCE)

if(ANDROID_ABI STREQUAL "arm64-v8a")
    # Her işlemci kuşağı için ayrı kitaplık derlenir; en hızlı uygun olan açılışta seçilir.
    set(GGML_BACKEND_DL ON CACHE BOOL "" FORCE)
    set(GGML_CPU_ALL_VARIANTS ON CACHE BOOL "" FORCE)
else()
    # Yalnızca Android'in bu mimaride her cihazda güvence verdiği komutlar kullanılır.
    foreach(feature AVX AVX2 BMI2 FMA F16C)
        set(GGML_${feature} OFF CACHE BOOL "" FORCE)
    endforeach()
endif()

include(FetchContent)
FetchContent_Declare(whisper
    URL https://github.com/ggml-org/whisper.cpp/archive/refs/tags/v1.9.6.tar.gz
    URL_HASH SHA256=7ab15dc88022d2425ad94dcffd8abbf1b6d7018089b4e48d6b40780738e0b445)
FetchContent_MakeAvailable(whisper)

add_library(altyazi_speech SHARED speech.cpp)
target_link_libraries(altyazi_speech PRIVATE whisper)
