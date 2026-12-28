cmake_minimum_required(VERSION 3.22)
project(speech C)
include(FetchContent)
set(OPUS_BUILD_TESTING OFF CACHE BOOL "")
set(OPUS_BUILD_PROGRAMS OFF CACHE BOOL "")
FetchContent_Declare(opus
    URL https://downloads.xiph.org/releases/opus/opus-1.5.2.tar.gz
    URL_HASH SHA256=65c1d2f78b9f2fb20082c38cbe47c951ad5839345876e46941612ee87f9a7ce1)
FetchContent_MakeAvailable(opus)
add_library(speech SHARED speech.c)
target_link_libraries(speech PRIVATE opus)
target_link_options(speech PRIVATE "-Wl,-z,max-page-size=16384")
