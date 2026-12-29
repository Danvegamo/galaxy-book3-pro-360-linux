// clean.h: cleans the camera video, 1920x1080 RGBA -> 1280x720 I420 (BT.601 limited range).
// 1) repairs the pink rows of libcamera's GPU mode; 2) scales down 3:2 by averaging, without skipping pixels;
// 3) averages over time where nothing moves; 4) smooths where something does, keeping edges; 5) restores sharpness.
// It works row by row, so the intermediate data fits in cache and each thread takes its own strip.
#include <immintrin.h>
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
enum { EW = 1920, EH = 1080, W = 1280, H = 720, CW = W / 2, CH = H / 2, N = W * H, CN = CW * CH, HILOS = 2, B = 8 };
typedef struct {
  float fuerza, nitidez, sig, sigc;
  int listo;
  float *Y, *U, *V, *pY, *pU;      // new frame and the previous one
  float *hY, *hU, *hV, *ed;        // average over time, and how many frames each pixel has
  float *nY, *nU, *nV, *edc;       // the average being written
} Limpia;

static float *plano(int n) {
  float *p = aligned_alloc(64, sizeof(float) * (n + 64));
  memset(p, 0, sizeof(float) * (n + 64));
  return p;
}
static void limpia_ini(Limpia *l, float fuerza, float nitidez) {
  memset(l, 0, sizeof *l);
  l->fuerza = fuerza; l->nitidez = nitidez; l->sig = 6; l->sigc = 3;
  l->Y = plano(N); l->pY = plano(N); l->hY = plano(N); l->nY = plano(N); l->ed = plano(N);
  l->U = plano(CN); l->V = plano(CN); l->pU = plano(CN); l->hU = plano(CN); l->hV = plano(CN);
  l->nU = plano(CN); l->nV = plano(CN); l->edc = plano(CN);
}
static inline int lim(int v, int n) { return v < 0 ? 0 : v >= n ? n - 1 : v; }
static inline void cambia(float **a, float **b) { float *t = *a; *a = *b; *b = t; }
static inline void bordes(float *c, int w) { c[-1] = c[-2] = c[0]; c[w] = c[w + 1] = c[w - 1]; }

// Noise in this frame: the median difference from the previous one barely notices motion.
static float ruido(const float *a, const float *b, int n) {
  int hist[512] = {0}, t = 0;
  for (int i = 0; i < n; i += 7) {
    if (a[i] < 4 || a[i] > 225) continue;
    int d = (int)(fabsf(a[i] - b[i]) * 8);
    hist[d > 511 ? 511 : d]++; t++;
  }
  if (t < 500) return 1;
  int c = 0, i = 0;
  for (; i < 512 && c < t / 2; i++) c += hist[i];
  return fminf(16, fmaxf(.3f, i / 8.f / (.6745f * 1.4142f)));
}

// Three input rows -> two luma rows and one chroma row.
static void reducir(const Limpia *l, const uint8_t *e, int paso, int y) {
  uint16_t g[2][EW * 4 + 16];
  uint16_t r[2][W * 4 + 16] __attribute__((aligned(32)));
  const uint8_t *p[3], *q[3];
  for (int j = 0; j < 3; j++) {
    int f = y * 3 + j;
    p[j] = q[j] = e + (size_t)f * paso;
    if (f == 0) p[j] = q[j] = e + paso;
    else if (f == 240 || f == 720) { p[j] = e + (size_t)(f - 1) * paso; q[j] = e + (size_t)(f + 1) * paso; }
  }
  for (int x = 0; x < EW * 4; x++) {
    int m = p[1][x] + q[1][x];
    g[0][x] = 2 * (p[0][x] + q[0][x]) + m;
    g[1][x] = m + 2 * (p[2][x] + q[2][x]);
  }
  #define C15(v) (short)((v) * 32768.f + ((v) < 0 ? -.5f : .5f))
  const __m256i kY = _mm256_setr_epi16(C15(.2568f), C15(.5041f), C15(.0979f), 0, C15(.2568f), C15(.5041f), C15(.0979f), 0,
                                       C15(.2568f), C15(.5041f), C15(.0979f), 0, C15(.2568f), C15(.5041f), C15(.0979f), 0);
  const __m128i kU = _mm_setr_epi16(C15(-.1482f), C15(-.2910f), C15(.4392f), 0, C15(-.1482f), C15(-.2910f), C15(.4392f), 0);
  const __m128i kV = _mm_setr_epi16(C15(.4392f), C15(-.3678f), C15(-.0714f), 0, C15(.4392f), C15(-.3678f), C15(-.0714f), 0);
  #undef C15
  const __m256i orden = _mm256_setr_epi32(0, 1, 4, 5, 2, 3, 6, 7);
  const __m256 eY = _mm256_set1_ps(1 / (18 * 32768.f));
  const __m128 eC = _mm_set1_ps(1 / (72 * 32768.f));
  for (int k = 0; k < 2; k++) {
    for (int x = 0; x < W / 2; x++) {  // [A B C] -> [2A+B, B+2C]
      __m128i ab = _mm_loadu_si128((const __m128i *)(g[k] + x * 12)), bc = _mm_loadu_si128((const __m128i *)(g[k] + x * 12 + 4));
      _mm_store_si128((__m128i *)(r[k] + x * 8), _mm_add_epi16(_mm_add_epi16(ab, bc), _mm_blend_epi16(ab, bc, 0xF0)));
    }
    float *o = l->Y + (2 * y + k) * W;
    for (int x = 0; x < W; x += 8) {
      __m256i a = _mm256_madd_epi16(_mm256_load_si256((const __m256i *)(r[k] + x * 4)), kY);
      __m256i b = _mm256_madd_epi16(_mm256_load_si256((const __m256i *)(r[k] + x * 4 + 16)), kY);
      _mm256_storeu_ps(o + x, _mm256_mul_ps(_mm256_cvtepi32_ps(_mm256_permutevar8x32_epi32(_mm256_hadd_epi32(a, b), orden)), eY));
    }
  }
  float *u = l->U + y * CW, *v = l->V + y * CW;
  for (int x = 0; x < CW; x += 2) {
    __m128i a = _mm_add_epi16(_mm_load_si128((const __m128i *)(r[0] + x * 8)), _mm_load_si128((const __m128i *)(r[1] + x * 8)));
    __m128i b = _mm_add_epi16(_mm_load_si128((const __m128i *)(r[0] + x * 8 + 8)), _mm_load_si128((const __m128i *)(r[1] + x * 8 + 8)));
    __m128i s = _mm_add_epi16(_mm_unpacklo_epi64(a, b), _mm_unpackhi_epi64(a, b));
    __m128i mu = _mm_madd_epi16(s, kU), mv = _mm_madd_epi16(s, kV);
    __m128 c = _mm_mul_ps(_mm_cvtepi32_ps(_mm_hadd_epi32(mu, mv)), eC);
    _mm_storel_pi((__m64 *)(u + x), c);
    _mm_storeh_pi((__m64 *)(v + x), c);
  }
}

// Difference between a row and the average, kept in a ring of 8 rows (edges repeat).
static inline void resta(float d[8][W], int f, const float *a, const float *h, int w, int alto) {
  const float *x = a + lim(f, alto) * w, *y = h + lim(f, alto) * w;
  float *o = d[f & 7];
  for (int i = 0; i < w; i++) o[i] = x[i] - y[i];
}
static inline void suma5(float d[8][W], int f, float *restrict c, int w) {
  const float *a = d[(f - 2) & 7], *b = d[(f - 1) & 7], *e = d[f & 7], *g = d[(f + 1) & 7], *h = d[(f + 2) & 7];
  for (int i = 0; i < w; i++) c[i] = a[i] + b[i] + e[i] + g[i] + h[i];
  bordes(c, w);
}

// Motion: difference of local averages against what noise would explain. Chroma rows y0..y1 (luma 2*y0..2*y1).
static void mover(Limpia *l, int y0, int y1) {
  float dY[8][W], dU[8][W], dV[8][W], s[CW], b1[W + 2 * B], b2[W + 2 * B], *c5 = b1 + B, *c3 = b2 + B;
  float maxed = 2 + 14 * l->fuerza, sg = l->sig, kc = .7f / (l->sigc * .30f) / 25, k5 = 1 / (sg * .30f) / 25, k3 = 1 / (sg * .46f) / 9;
  for (int f = 2 * y0 - 2; f < 2 * y0 + 2; f++) resta(dY, f, l->Y, l->hY, W, H);
  for (int f = y0 - 2; f < y0 + 2; f++) { resta(dU, f, l->U, l->hU, CW, CH); resta(dV, f, l->V, l->hV, CW, CH); }
  for (int cy = y0; cy < y1; cy++) {
    resta(dU, cy + 2, l->U, l->hU, CW, CH); resta(dV, cy + 2, l->V, l->hV, CW, CH);
    suma5(dU, cy, c5, CW); suma5(dV, cy, c3, CW);
    for (int x = 0; x < CW; x++)
      s[x] = (fabsf(c5[x - 2] + c5[x - 1] + c5[x] + c5[x + 1] + c5[x + 2]) + fabsf(c3[x - 2] + c3[x - 1] + c3[x] + c3[x + 1] + c3[x + 2])) * kc;
    for (int y = 2 * cy; y < 2 * cy + 2; y++) {
      resta(dY, y + 2, l->Y, l->hY, W, H);
      suma5(dY, y, c5, W);
      const float *a = dY[(y - 1) & 7], *m = dY[y & 7], *z = dY[(y + 1) & 7], *h = l->hY + y * W;
      for (int x = 0; x < W; x++) c3[x] = a[x] + m[x] + z[x];
      bordes(c3, W);
      float *restrict E = l->ed + y * W, *restrict o = l->nY + y * W;
      for (int x = 0; x < W; x++) {
        float q = fmaxf(fabsf(c5[x - 2] + c5[x - 1] + c5[x] + c5[x + 1] + c5[x + 2]) * k5, fabsf(c3[x - 1] + c3[x] + c3[x + 1]) * k3);
        float t = (fmaxf(q, s[x >> 1]) - 2.4f) * .4f;
        t = fminf(1, fmaxf(0, t));
        float n = fminf(maxed, E[x] * (1 - t) + 1);
        E[x] = n; o[x] = h[x] + m[x] / n;
      }
    }
    const float *E = l->ed + 2 * cy * W, *u = dU[cy & 7], *v = dV[cy & 7];
    int i = cy * CW;
    for (int x = 0; x < CW; x++) {
      float n = E[2 * x];
      l->edc[i + x] = n; l->nU[i + x] = l->hU[i + x] + u[x] / n; l->nV[i + x] = l->hV[i + x] + v[x] / n;
    }
  }
}

// Lee filter: removes only the variation that fits in the remaining noise; edges vary more, so they stay.
static void suavizar(const float *a, const float *edad, float *restrict o, int y, int w, int h, float s2) {
  float b1[W + 2 * B], b2[W + 2 * B], *c = b1 + B, *d = b2 + B;
  const float *f[5], *x = a + y * w, *e = edad + y * w;
  for (int j = 0; j < 5; j++) f[j] = a + lim(y + j - 2, h) * w;
  for (int i = 0; i < w; i++) {
    c[i] = f[0][i] + f[1][i] + f[2][i] + f[3][i] + f[4][i];
    d[i] = f[0][i] * f[0][i] + f[1][i] * f[1][i] + f[2][i] * f[2][i] + f[3][i] * f[3][i] + f[4][i] * f[4][i];
  }
  bordes(c, w); bordes(d, w);
  for (int i = 0; i < w; i++) {
    float m = (c[i - 2] + c[i - 1] + c[i] + c[i + 1] + c[i + 2]) * .04f;
    float v = (d[i - 2] + d[i - 1] + d[i] + d[i + 1] + d[i + 2]) * .04f - m * m;
    float k = fminf(1, fmaxf(0, (v - s2 / e[i]) / (v + .01f)));
    o[i] = m + k * (x[i] - m);
  }
}

// Smoothing, then sharpening only on detail above the remaining noise.
static void terminar(const Limpia *l, uint8_t *sal, int y0, int y1) {
  float r[4][W], b1[W + 2 * B], *c = b1 + B, t[CW], sg = l->sig, s2 = sg * sg * (.9f * l->fuerza + .1f), sc2 = l->sigc * l->sigc * 3, am = l->nitidez;
  for (int f = 2 * y0 - 1; f < 2 * y0 + 1; f++) suavizar(l->hY, l->ed, r[f & 3], lim(f, H), W, H, s2);
  for (int y = 2 * y0; y < 2 * y1; y++) {
    suavizar(l->hY, l->ed, r[(y + 1) & 3], lim(y + 1, H), W, H, s2);
    const float *a = r[(y - 1) & 3], *m = r[y & 3], *z = r[(y + 1) & 3], *e = l->ed + y * W;
    for (int x = 0; x < W; x++) c[x] = a[x] + m[x] + z[x];
    bordes(c, W);
    uint8_t *restrict o = sal + y * W;
    for (int x = 0; x < W; x++) {
      float q = m[x] - (c[x - 1] + c[x] + c[x + 1]) * (1 / 9.f);
      float g = fminf(10, fmaxf(0, fabsf(q) - sg * .5f / sqrtf(e[x])));
      o[x] = (uint8_t)(int)fminf(235, fmaxf(16, 16.5f + m[x] + am * copysignf(g, q)));
    }
  }
  for (int p = 0; p < 2; p++) for (int y = y0; y < y1; y++) {
    suavizar(p ? l->hV : l->hU, l->edc, t, y, CW, CH, sc2);
    uint8_t *restrict o = sal + N + p * CN + y * CW;
    for (int x = 0; x < CW; x++) o[x] = (uint8_t)(int)fminf(240, fmaxf(16, 128.5f + t[x]));
  }
}

static void limpia_cuadro(Limpia *l, const uint8_t *e, int paso, uint8_t *sal) {
  cambia(&l->Y, &l->pY); cambia(&l->U, &l->pU);
  #pragma omp parallel for schedule(static)
  for (int y = 0; y < CH; y++) reducir(l, e, paso, y);
  if (!l->listo) {
    memcpy(l->hY, l->Y, N * 4); memcpy(l->hU, l->U, CN * 4); memcpy(l->hV, l->V, CN * 4);
    for (int i = 0; i < N; i++) l->ed[i] = 1;
    l->listo = 1;
  } else {
    l->sig += .1f * (ruido(l->Y, l->pY, N) - l->sig);
    l->sigc += .1f * (ruido(l->U, l->pU, CN) - l->sigc);
  }
  #pragma omp parallel for schedule(static)
  for (int i = 0; i < HILOS; i++) mover(l, CH * i / HILOS, CH * (i + 1) / HILOS);
  cambia(&l->hY, &l->nY); cambia(&l->hU, &l->nU); cambia(&l->hV, &l->nV);
  #pragma omp parallel for schedule(static)
  for (int i = 0; i < HILOS; i++) terminar(l, sal, CH * i / HILOS, CH * (i + 1) / HILOS);
}
