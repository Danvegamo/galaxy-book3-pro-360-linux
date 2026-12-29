// clean-camera: adds a "Clean camera" to PipeWire. It takes the real camera at 1080p, removes the grain and gives 720p.
// The real camera is on only while an application uses this one. Usage: clean-camera [strength 0..1] [sharpness 0..1]
#include "clean.h"
#include <errno.h>
#include <linux/dma-buf.h>
#include <pipewire/pipewire.h>
#include <signal.h>
#include <spa/param/buffers.h>
#include <spa/param/video/format-utils.h>
#include <stdio.h>
#include <sys/ioctl.h>
#define REAL "libcamera_input.__SB_.PC00.LNK0"

static struct pw_main_loop *loop;
static struct pw_core *core;
static struct pw_stream *ent, *sal;
static struct spa_hook gE, gS, gC;
static struct spa_source *temporizador;
static Limpia L;
static uint8_t *cuadro;
static int hay, quiere, llegaron, fallos;
static uint64_t seq;

static void sync_dma(struct spa_data *d, uint64_t f) {
  if (d->type != SPA_DATA_DmaBuf) return;
  struct dma_buf_sync s = {f | DMA_BUF_SYNC_READ};
  ioctl(d->fd, DMA_BUF_IOCTL_SYNC, &s);
}

// ---- Input: the real camera at 1920x1080
static void e_proceso(void *_) {
  struct pw_buffer *b = NULL, *t;
  while ((t = pw_stream_dequeue_buffer(ent))) {  // if several piled up, only the last one matters
    if (b) pw_stream_queue_buffer(ent, b);
    b = t;
  }
  if (!b) return;
  struct spa_data *d = &b->buffer->datas[0];
  int p = d->chunk->stride > 0 ? d->chunk->stride : EW * 4;
  if (d->data && d->chunk->size >= (size_t)p * (EH - 1) && !(d->chunk->flags & SPA_CHUNK_FLAG_CORRUPTED)) {
    sync_dma(d, DMA_BUF_SYNC_START);
    limpia_cuadro(&L, (uint8_t *)d->data + d->chunk->offset, p, cuadro);
    sync_dma(d, DMA_BUF_SYNC_END);
    hay = 1;
    llegaron++;
    if (quiere) pw_stream_trigger_process(sal);
  }
  pw_stream_queue_buffer(ent, b);
}

static void e_formato(void *_, uint32_t id, const struct spa_pod *p) {
  if (!p || id != SPA_PARAM_Format) return;
  uint8_t z[512];
  struct spa_pod_builder b = SPA_POD_BUILDER_INIT(z, sizeof z);
  const struct spa_pod *q = spa_pod_builder_add_object(&b, SPA_TYPE_OBJECT_ParamBuffers, SPA_PARAM_Buffers,
      SPA_PARAM_BUFFERS_dataType, SPA_POD_CHOICE_FLAGS_Int((1 << SPA_DATA_MemPtr) | (1 << SPA_DATA_MemFd) | (1 << SPA_DATA_DmaBuf)));
  pw_stream_update_params(ent, &q, 1);
}

static void e_estado(void *_, enum pw_stream_state a, enum pw_stream_state n, const char *err) {
  fprintf(stderr, "input: %s %s\n", pw_stream_state_as_string(n), err ? err : "");
}

static const struct pw_stream_events evE = {
    PW_VERSION_STREAM_EVENTS, .process = e_proceso, .param_changed = e_formato, .state_changed = e_estado};

static void encender(void) {
  if (ent) return;
  L.listo = 0;
  hay = 0;
  ent = pw_stream_new(core, "clean-camera-input", pw_properties_new(PW_KEY_MEDIA_TYPE, "Video", PW_KEY_MEDIA_CATEGORY, "Capture",
      PW_KEY_MEDIA_ROLE, "Camera", PW_KEY_TARGET_OBJECT, REAL, PW_KEY_NODE_DONT_RECONNECT, "true", NULL));
  pw_stream_add_listener(ent, &gE, &evE, NULL);
  uint8_t z[1024];
  struct spa_pod_builder b = SPA_POD_BUILDER_INIT(z, sizeof z);
  const struct spa_pod *q = spa_pod_builder_add_object(&b, SPA_TYPE_OBJECT_Format, SPA_PARAM_EnumFormat,
      SPA_FORMAT_mediaType, SPA_POD_Id(SPA_MEDIA_TYPE_video), SPA_FORMAT_mediaSubtype, SPA_POD_Id(SPA_MEDIA_SUBTYPE_raw),
      SPA_FORMAT_VIDEO_format, SPA_POD_CHOICE_ENUM_Id(3, SPA_VIDEO_FORMAT_RGBA, SPA_VIDEO_FORMAT_RGBA, SPA_VIDEO_FORMAT_RGBx),
      SPA_FORMAT_VIDEO_size, SPA_POD_Rectangle(&SPA_RECTANGLE(EW, EH)));
  pw_stream_connect(ent, PW_DIRECTION_INPUT, PW_ID_ANY, PW_STREAM_FLAG_AUTOCONNECT | PW_STREAM_FLAG_MAP_BUFFERS, &q, 1);
}

static void apagar(void) {
  if (!ent) return;
  spa_hook_remove(&gE);
  pw_stream_destroy(ent);
  ent = NULL;
  hay = 0;
  fprintf(stderr, "real camera off\n");
}

// Changes wait a moment: applications try the camera, drop it and ask for it again.
// While in use it keeps watch: if the real camera stops giving frames, it opens it again.
static void programar(int ms);
static void revisar(void *_, uint64_t n) {
  if (!quiere) {
    fallos = 0;
    apagar();
    return;
  }
  if (ent && !llegaron) {
    fprintf(stderr, "no frames: reopening the real camera (%d)\n", ++fallos);
    apagar();
    programar(300);
    return;
  }
  if (ent) fallos = 0;
  llegaron = 0;
  encender();
  programar(fallos > 3 ? 10000 : 3000);
}

static void programar(int ms) {
  struct timespec v = {ms / 1000, (ms % 1000) * 1000000L + 1};
  pw_loop_update_timer(pw_main_loop_get_loop(loop), temporizador, &v, NULL, false);
}

// ---- Output: the "Clean camera"
static void s_estado(void *_, enum pw_stream_state a, enum pw_stream_state n, const char *err) {
  fprintf(stderr, "output: %s %s\n", pw_stream_state_as_string(n), err ? err : "");
  quiere = n == PW_STREAM_STATE_STREAMING;
  llegaron = 1;  // the first deadline starts from zero
  programar(quiere ? 1 : 1500);
  if (n == PW_STREAM_STATE_ERROR || n == PW_STREAM_STATE_UNCONNECTED) pw_main_loop_quit(loop);
}

static void s_proceso(void *_) {
  struct pw_buffer *b = pw_stream_dequeue_buffer(sal);
  if (!b) return;
  struct spa_data *d = &b->buffer->datas[0];
  d->chunk->offset = 0;
  d->chunk->stride = W;
  d->chunk->flags = 0;
  d->chunk->size = 0;
  if (d->data && hay) {
    memcpy(d->data, cuadro, N * 3 / 2);
    d->chunk->size = N * 3 / 2;
  }
  struct spa_meta_header *h = spa_buffer_find_meta_data(b->buffer, SPA_META_Header, sizeof *h);
  if (h) {
    h->pts = pw_stream_get_nsec(sal);
    h->flags = 0;
    h->seq = seq++;
    h->dts_offset = 0;
  }
  pw_stream_queue_buffer(sal, b);
}

static void s_formato(void *_, uint32_t id, const struct spa_pod *p) {
  if (!p || id != SPA_PARAM_Format) return;
  uint8_t z[1024];
  struct spa_pod_builder b = SPA_POD_BUILDER_INIT(z, sizeof z);
  const struct spa_pod *q[2];
  q[0] = spa_pod_builder_add_object(&b, SPA_TYPE_OBJECT_ParamBuffers, SPA_PARAM_Buffers,
      SPA_PARAM_BUFFERS_buffers, SPA_POD_CHOICE_RANGE_Int(6, 3, 12), SPA_PARAM_BUFFERS_blocks, SPA_POD_Int(1),
      SPA_PARAM_BUFFERS_size, SPA_POD_Int(N * 3 / 2), SPA_PARAM_BUFFERS_stride, SPA_POD_Int(W));
  q[1] = spa_pod_builder_add_object(&b, SPA_TYPE_OBJECT_ParamMeta, SPA_PARAM_Meta,
      SPA_PARAM_META_type, SPA_POD_Id(SPA_META_Header), SPA_PARAM_META_size, SPA_POD_Int(sizeof(struct spa_meta_header)));
  pw_stream_update_params(sal, q, 2);
}

static const struct pw_stream_events evS = {
    PW_VERSION_STREAM_EVENTS, .process = s_proceso, .param_changed = s_formato, .state_changed = s_estado};

static void fin(void *_, int s) { pw_main_loop_quit(loop); }

static void c_error(void *_, uint32_t id, int s, int res, const char *m) {
  fprintf(stderr, "pipewire %u: %s\n", id, m);
  if (id == PW_ID_CORE && res == -EPIPE) pw_main_loop_quit(loop);
}
static const struct pw_core_events evC = {PW_VERSION_CORE_EVENTS, .error = c_error};

int main(int c, char **v) {
  pw_init(&c, &v);
  limpia_ini(&L, c > 1 ? strtof(v[1], 0) : 1, c > 2 ? strtof(v[2], 0) : .5f);
  cuadro = malloc(N * 3 / 2);
  loop = pw_main_loop_new(NULL);
  struct pw_loop *l = pw_main_loop_get_loop(loop);
  pw_loop_add_signal(l, SIGINT, fin, NULL);
  pw_loop_add_signal(l, SIGTERM, fin, NULL);
  temporizador = pw_loop_add_timer(l, revisar, NULL);
  core = pw_context_connect(pw_context_new(l, NULL, 0), NULL, 0);
  if (!core) {
    fprintf(stderr, "PipeWire is not running\n");
    return 1;
  }
  pw_core_add_listener(core, &gC, &evC, NULL);
  sal = pw_stream_new(core, "clean_camera", pw_properties_new(PW_KEY_MEDIA_CLASS, "Video/Source", PW_KEY_MEDIA_ROLE, "Camera",
      PW_KEY_NODE_NAME, "clean_camera", PW_KEY_NODE_DESCRIPTION, "Clean camera", PW_KEY_PRIORITY_SESSION, "2000", NULL));
  pw_stream_add_listener(sal, &gS, &evS, NULL);
  uint8_t z[1024];
  struct spa_pod_builder b = SPA_POD_BUILDER_INIT(z, sizeof z);
  const struct spa_pod *q = spa_pod_builder_add_object(&b, SPA_TYPE_OBJECT_Format, SPA_PARAM_EnumFormat,
      SPA_FORMAT_mediaType, SPA_POD_Id(SPA_MEDIA_TYPE_video), SPA_FORMAT_mediaSubtype, SPA_POD_Id(SPA_MEDIA_SUBTYPE_raw),
      SPA_FORMAT_VIDEO_format, SPA_POD_Id(SPA_VIDEO_FORMAT_I420), SPA_FORMAT_VIDEO_size, SPA_POD_Rectangle(&SPA_RECTANGLE(W, H)),
      SPA_FORMAT_VIDEO_framerate, SPA_POD_Fraction(&SPA_FRACTION(30, 1)));
  pw_stream_connect(sal, PW_DIRECTION_OUTPUT, PW_ID_ANY, PW_STREAM_FLAG_DRIVER | PW_STREAM_FLAG_MAP_BUFFERS, &q, 1);
  pw_main_loop_run(loop);
  apagar();
  return 0;
}
