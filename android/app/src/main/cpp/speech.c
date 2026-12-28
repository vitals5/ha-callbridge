#include <jni.h>
#include <stdint.h>
#include <opus.h>

#define METHOD(name) Java_uk_vsnet_callbridge_audio_Opus_##name

JNIEXPORT jlong JNICALL METHOD(create)(JNIEnv *env, jobject self, jboolean encode) {
    int error;
    if (!encode) return (intptr_t)opus_decoder_create(16000, 1, &error);
    OpusEncoder *encoder = opus_encoder_create(16000, 1, OPUS_APPLICATION_VOIP, &error);
    if (encoder) opus_encoder_ctl(encoder, OPUS_SET_BITRATE(24000));
    return (intptr_t)encoder;
}

JNIEXPORT jbyteArray JNICALL METHOD(process)(JNIEnv *env, jobject self, jlong ptr, jboolean encode, jbyteArray data) {
    if (!ptr) return NULL;
    int size = (*env)->GetArrayLength(env, data);
    if (size > 1275 || (encode && size != 640)) return NULL;
    union { unsigned char bytes[1276]; opus_int16 pcm[638]; } input, output;
    (*env)->GetByteArrayRegion(env, data, 0, size, (jbyte*)input.bytes);
    int n = encode
        ? opus_encode((OpusEncoder*)(intptr_t)ptr, input.pcm, 320, output.bytes, 1275)
        : 2 * opus_decode((OpusDecoder*)(intptr_t)ptr, size ? input.bytes : NULL, size, output.pcm, 320, 0);
    if (n <= 0 || (!encode && n != 640)) return NULL;
    jbyteArray result = (*env)->NewByteArray(env, n);
    if (result) (*env)->SetByteArrayRegion(env, result, 0, n, (jbyte*)output.bytes);
    return result;
}

JNIEXPORT void JNICALL METHOD(destroy)(JNIEnv *env, jobject self, jlong ptr, jboolean encode) {
    if (encode) opus_encoder_destroy((OpusEncoder*)(intptr_t)ptr);
    else opus_decoder_destroy((OpusDecoder*)(intptr_t)ptr);
}
