// render4: full-scene SDF raymarcher for "Most Loyal Dogs in Mythology".
// stdin, one frame per line:
//   W H camx camy camz tx ty tz fov scene time p0..p7 nobj [type px py pz yaw pitch scale prm nq q0..q(nq-1)]*nobj
// stdout per frame: RGB8 (W*H*3, tonemapped sRGB), glow RGB8 (W*H*3), depth8 (W*H)
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#include <stdint.h>
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#endif

typedef struct { float x, y, z; } v3;
static inline v3 V(float x, float y, float z) { v3 r = {x, y, z}; return r; }
static inline v3 add(v3 a, v3 b) { return V(a.x + b.x, a.y + b.y, a.z + b.z); }
static inline v3 sub(v3 a, v3 b) { return V(a.x - b.x, a.y - b.y, a.z - b.z); }
static inline v3 mul(v3 a, float s) { return V(a.x * s, a.y * s, a.z * s); }
static inline v3 vmul(v3 a, v3 b) { return V(a.x * b.x, a.y * b.y, a.z * b.z); }
static inline float dot(v3 a, v3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline float len(v3 a) { return sqrtf(dot(a, a)); }
static inline v3 norm(v3 a) { float l = len(a); return l > 1e-9f ? mul(a, 1.0f / l) : V(0, 1, 0); }
static inline v3 cross(v3 a, v3 b) { return V(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x); }
static inline float clampf(float x, float a, float b) { return x < a ? a : (x > b ? b : x); }
static inline float mixf(float a, float b, float t) { return a + (b - a) * t; }
static inline v3 mixv(v3 a, v3 b, float t) { return add(a, mul(sub(b, a), t)); }
static inline float sstep(float a, float b, float x) { float t = clampf((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); }
static inline float signf(float x) { return x < 0 ? -1.f : 1.f; }
static inline float len2(float x, float y) { return sqrtf(x * x + y * y); }
static inline v3 rotX(v3 p, float a) { float c = cosf(a), s = sinf(a); return V(p.x, c * p.y - s * p.z, s * p.y + c * p.z); }
static inline v3 rotY(v3 p, float a) { float c = cosf(a), s = sinf(a); return V(c * p.x + s * p.z, p.y, -s * p.x + c * p.z); }
static inline v3 rotZ(v3 p, float a) { float c = cosf(a), s = sinf(a); return V(c * p.x - s * p.y, s * p.x + c * p.y, p.z); }
static inline float smin(float a, float b, float k) { float h = clampf(0.5f + 0.5f * (b - a) / k, 0, 1); return mixf(b, a, h) - k * h * (1 - h); }

static float gtime; static int scene; static float SP[8];
// ---------- noise ----------
static inline float hash3(int x, int y, int z) {
    uint32_t h = (uint32_t)x * 374761393u + (uint32_t)y * 668265263u + (uint32_t)z * 2147483647u;
    h = (h ^ (h >> 13)) * 1274126177u; h ^= h >> 16; return (h & 0xffffff) / 16777215.0f;
}
static float vnoise(v3 p) {
    int ix = (int)floorf(p.x), iy = (int)floorf(p.y), iz = (int)floorf(p.z);
    float fx = p.x - ix, fy = p.y - iy, fz = p.z - iz;
    fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy); fz = fz * fz * (3 - 2 * fz);
    float a = mixf(hash3(ix, iy, iz), hash3(ix + 1, iy, iz), fx), b = mixf(hash3(ix, iy + 1, iz), hash3(ix + 1, iy + 1, iz), fx);
    float c = mixf(hash3(ix, iy, iz + 1), hash3(ix + 1, iy, iz + 1), fx), d = mixf(hash3(ix, iy + 1, iz + 1), hash3(ix + 1, iy + 1, iz + 1), fx);
    return mixf(mixf(a, b, fy), mixf(c, d, fy), fz);
}
static float fbm(v3 p) { return 0.5f * vnoise(p) + 0.28f * vnoise(mul(p, 2.03f)) + 0.14f * vnoise(mul(p, 4.07f)) + 0.08f * vnoise(mul(p, 8.1f)); }
static float n2(float x, float z) { return vnoise(V(x, 0.37f, z)); }
static float fbm2(float x, float z) { return 0.5f * n2(x, z) + 0.27f * n2(x * 2.1f, z * 2.1f) + 0.14f * n2(x * 4.3f, z * 4.3f) + 0.07f * n2(x * 8.7f, z * 8.7f); }

// ---------- primitives ----------
static float sdRoundCone(v3 p, v3 a, v3 b, float r1, float r2) {
    v3 ba = sub(b, a); float l2 = dot(ba, ba); if (l2 < 1e-8f) return len(sub(p, a)) - fmaxf(r1, r2);
    float rr = r1 - r2; float a2 = l2 - rr * rr; float il2 = 1.0f / l2;
    v3 pa = sub(p, a); float y = dot(pa, ba); float z = y - l2;
    v3 xv = sub(mul(pa, l2), mul(ba, y)); float x2 = dot(xv, xv); float y2 = y * y * l2; float z2 = z * z * l2;
    float k = signf(rr) * rr * rr * x2;
    if (signf(z) * a2 * z2 > k) return sqrtf(x2 + z2) * il2 - r2;
    if (signf(y) * a2 * y2 < k) return sqrtf(x2 + y2) * il2 - r1;
    return (sqrtf(x2 * a2 * il2) + y * rr) * il2 - r1;
}
static float sdCap(v3 p, v3 a, v3 b, float r) {
    v3 pa = sub(p, a), ba = sub(b, a); float h = clampf(dot(pa, ba) / fmaxf(dot(ba, ba), 1e-9f), 0, 1);
    return len(sub(pa, mul(ba, h))) - r;
}
static float sdTorus(v3 p, float R, float r) { return len2(len2(p.x, p.z) - R, p.y) - r; }
static float sdCyl(v3 p, float h, float r) { float dx = len2(p.x, p.z) - r, dy = fabsf(p.y) - h; return fminf(fmaxf(dx, dy), 0) + len2(fmaxf(dx, 0), fmaxf(dy, 0)); }
static float sdBox(v3 p, v3 b, float r) {
    v3 q = V(fabsf(p.x) - b.x, fabsf(p.y) - b.y, fabsf(p.z) - b.z);
    return len(V(fmaxf(q.x, 0), fmaxf(q.y, 0), fmaxf(q.z, 0))) + fminf(fmaxf(q.x, fmaxf(q.y, q.z)), 0) - r;
}
static float sdEll(v3 p, v3 r) {
    float k0 = len(V(p.x / r.x, p.y / r.y, p.z / r.z)), k1 = len(V(p.x / (r.x * r.x), p.y / (r.y * r.y), p.z / (r.z * r.z)));
    return k0 * (k0 - 1.0f) / fmaxf(k1, 1e-6f);
}
static float sdSph(v3 p, float r) { return len(p) - r; }

// ---------- materials ----------
enum { M_NONE = 0, M_FUR, M_NOSE, M_EYE, M_EYEW, M_TONGUE, M_TEETH, M_FEATHER, M_GOLD, M_IRON, M_STONE, M_WOOD, M_DIRT, M_SNOW,
       M_ROCK, M_HAY, M_CLOTHW, M_SKIN, M_HAIR, M_CLOTH, M_CLOTH2, M_BOOT, M_BEARD, M_MOUTH, M_WHITE, M_STEEL, M_GLOWSOUL,
       M_WATER, M_FLAME, M_CLOUD, M_MARBLE, M_PLANT, M_BLANKET, M_GEM, M_BONE, M_SAND };
typedef struct { float d; int m; } hit;
#define M_PAL 100
enum { P_HFUR, P_HFACE, P_RED, P_DARK, P_WHITE, P_CLOUD, P_SUN, P_PINK, P_SKYBLUE, P_GREEN, P_LEAF, P_BARK, P_SAFFRON, P_BEARD, P_TEAL, P_NAVY, P_PURPLE, P_GREY, P_BLUESKIN, P_MOON, P_SAND, P_ROCKB, P_ROCKL, P_SEA, P_ORANGE, P_YELLOW, P_BLACK, P_GRASS, P_TREE, P_MARBLE, P_THATCH, P_HUT, P_WINDOW, P_DRAGON, P_DRAGONB, P_FIN, P_MOUTHR, P_EYEGLOW, P_SHESHA, P_SHESHAB, P_HOOD, P_CONCH, P_ROCKG, P_BLANKETB, P_CLOTHW, P_PALM, P_TRUNK, P_PEAK, P_CYPRESS, P_SKOLL, P_HATI, NPAL };
static v3 PAL[64]; static float PALR[64]; static int PALE[64];
static void initPal(void) {
    for (int i = 0; i < 64; i++) { PAL[i] = V(0.5f, 0.5f, 0.5f); PALR[i] = 0.6f; PALE[i] = 0; }
    PAL[P_HFUR] = V(0.85f, 0.2f, 0.04f); PALR[P_HFUR] = 0.7f;
    PAL[P_HFACE] = V(1.0f, 0.72f, 0.5f); PALR[P_HFACE] = 0.55f;
    PAL[P_RED] = V(0.85f, 0.05f, 0.06f);
    PAL[P_DARK] = V(0.02f, 0.015f, 0.02f); PALR[P_DARK] = 0.15f;
    PAL[P_WHITE] = V(1.0f, 1.0f, 1.0f); PALR[P_WHITE] = 0.2f;
    PAL[P_CLOUD] = V(1.0f, 1.0f, 1.0f); PALR[P_CLOUD] = 1.0f;
    PAL[P_SUN] = V(1.0f, 0.85f, 0.3f); PALE[P_SUN] = 1;
    PAL[P_PINK] = V(0.95f, 0.4f, 0.45f);
    PAL[P_GREEN] = V(0.25f, 0.7f, 0.15f); PAL[P_LEAF] = V(0.15f, 0.55f, 0.12f); PAL[P_BARK] = V(0.4f, 0.22f, 0.1f);
    PAL[P_SAFFRON] = V(1.0f, 0.5f, 0.05f); PAL[P_BEARD] = V(0.95f, 0.95f, 0.92f);
    PAL[P_TEAL] = V(0.05f, 0.6f, 0.6f); PAL[P_NAVY] = V(0.03f, 0.06f, 0.25f); PAL[P_PURPLE] = V(0.45f, 0.1f, 0.7f);
    PAL[P_GREY] = V(0.35f, 0.36f, 0.4f); PAL[P_BLUESKIN] = V(0.15f, 0.35f, 0.9f); PAL[P_MOON] = V(0.95f, 0.95f, 0.85f); PALE[P_MOON] = 1;
    PAL[P_SAND] = V(0.95f, 0.75f, 0.45f); PAL[P_ROCKB] = V(0.55f, 0.3f, 0.18f); PAL[P_ROCKL] = V(0.8f, 0.5f, 0.3f);
    PAL[P_SEA] = V(0.0f, 0.55f, 0.75f); PAL[P_ORANGE] = V(1.0f, 0.45f, 0.0f); PAL[P_YELLOW] = V(1.0f, 0.85f, 0.1f); PAL[P_BLACK] = V(0.0f, 0.0f, 0.0f);
    PAL[P_GRASS] = V(0.3f, 0.72f, 0.12f); PALR[P_GRASS] = 0.9f; PAL[P_TREE] = V(0.1f, 0.5f, 0.12f); PALR[P_TREE] = 0.85f;
    PAL[P_MARBLE] = V(0.95f, 0.92f, 0.85f); PALR[P_MARBLE] = 0.4f; PAL[P_THATCH] = V(0.85f, 0.65f, 0.3f); PALR[P_THATCH] = 0.95f;
    PAL[P_HUT] = V(0.55f, 0.32f, 0.15f); PAL[P_WINDOW] = V(1.0f, 0.65f, 0.25f); PALE[P_WINDOW] = 1;
    PAL[P_DRAGON] = V(0.02f, 0.55f, 0.5f); PALR[P_DRAGON] = 0.35f; PAL[P_DRAGONB] = V(0.95f, 0.85f, 0.55f); PAL[P_FIN] = V(0.9f, 0.15f, 0.1f);
    PAL[P_MOUTHR] = V(0.55f, 0.02f, 0.05f); PAL[P_EYEGLOW] = V(1.0f, 0.85f, 0.1f); PALE[P_EYEGLOW] = 1;
    PAL[P_SHESHA] = V(0.08f, 0.1f, 0.42f); PALR[P_SHESHA] = 0.35f; PAL[P_SHESHAB] = V(0.75f, 0.8f, 0.95f); PAL[P_HOOD] = V(0.12f, 0.14f, 0.55f);
    PAL[P_CONCH] = V(1.0f, 0.97f, 0.9f); PALR[P_CONCH] = 0.25f; PAL[P_ROCKG] = V(0.45f, 0.43f, 0.42f); PAL[P_BLANKETB] = V(0.2f, 0.45f, 0.9f);
    PAL[P_CLOTHW] = V(0.98f, 0.96f, 0.9f); PAL[P_PALM] = V(0.15f, 0.6f, 0.2f); PAL[P_TRUNK] = V(0.5f, 0.33f, 0.18f);
    PAL[P_PEAK] = V(0.62f, 0.42f, 0.32f); PALR[P_PEAK] = 0.9f; PAL[P_CYPRESS] = V(0.06f, 0.32f, 0.12f);
    PAL[P_SKYBLUE] = V(0.35f, 0.7f, 0.95f); PALR[P_SKYBLUE] = 0.1f;
    PAL[P_SKOLL] = V(0.12f, 0.1f, 0.12f); PALR[P_SKOLL] = 0.7f; PAL[P_HATI] = V(0.7f, 0.78f, 0.95f); PALR[P_HATI] = 0.7f;
}
#define PM(x) (M_PAL + (x))
static inline void U(hit *h, float d, int m) { if (d < h->d) { h->d = d; h->m = m; } }

// =====================================================================================
//                                       DOGS
// =====================================================================================
typedef struct {
    float Hw, Lb, cd, cw, tuck, legR, neckL, neckR, headL, headW, muzL, muzR, earS, tailL, tailR, fur, eyeS;
    int earT, tailT, coat, pattern, wings;
    v3 c1, c2, c3, nose;
} dogStyle;
// coat: 0 hairless 1 short 2 wiry 3 fluffy 4 silky(feathered)
// pattern: 0 plain 1 white chest/socks/muzzle 2 black ears 3 wolf saddle 4 feathered sighthound 5 pariah
static dogStyle DS[10];
static void initDogs(void) {
    //                 Hw    Lb    cd    cw     tuck  legR   neckL neckR  headL headW  muzL  muzR   earS  tailL tailR  fur    eyeS
    DS[0] = (dogStyle){0.86f, 0.80f, 0.40f, 0.12f, 0.55f, 0.034f, 0.30f, 0.075f, 0.17f, 0.085f, 0.17f, 0.045f, 0.07f, 0.55f, 0.03f, 0.016f, 1.0f, 1, 0, 2, 0, 0,
                       V(0.30f, 0.29f, 0.27f), V(0.42f, 0.41f, 0.38f), V(0.18f, 0.17f, 0.16f), V(0.03f, 0.03f, 0.03f)};
    DS[1] = (dogStyle){0.74f, 0.80f, 0.45f, 0.12f, 0.45f, 0.036f, 0.24f, 0.085f, 0.17f, 0.09f, 0.15f, 0.05f, 0.085f, 0.48f, 0.05f, 0.022f, 0.85f, 0, 0, 3, 3, 0,
                       V(0.34f, 0.3f, 0.25f), V(0.62f, 0.58f, 0.52f), V(0.12f, 0.11f, 0.1f), V(0.02f, 0.02f, 0.02f)};
    DS[2] = (dogStyle){0.60f, 0.62f, 0.44f, 0.095f, 0.6f, 0.026f, 0.19f, 0.055f, 0.14f, 0.068f, 0.155f, 0.04f, 0.11f, 0.42f, 0.022f, 0.0f, 1.0f, 2, 2, 1, 1, 0,
                       V(0.5f, 0.28f, 0.11f), V(0.82f, 0.78f, 0.7f), V(0.36f, 0.19f, 0.08f), V(0.05f, 0.035f, 0.03f)};
    DS[3] = (dogStyle){0.56f, 0.6f, 0.42f, 0.085f, 0.6f, 0.024f, 0.24f, 0.055f, 0.14f, 0.065f, 0.13f, 0.036f, 0.15f, 0.45f, 0.018f, 0.0f, 1.0f, 0, 2, 0, 0, 0,
                       V(0.09f, 0.09f, 0.1f), V(0.14f, 0.13f, 0.14f), V(0.07f, 0.07f, 0.08f), V(0.02f, 0.02f, 0.02f)};
    DS[4] = (dogStyle){0.66f, 0.66f, 0.42f, 0.08f, 0.8f, 0.022f, 0.28f, 0.05f, 0.15f, 0.06f, 0.16f, 0.032f, 0.12f, 0.58f, 0.02f, 0.0f, 1.0f, 2, 2, 4, 4, 0,
                       V(0.72f, 0.58f, 0.4f), V(0.88f, 0.82f, 0.7f), V(0.6f, 0.44f, 0.27f), V(0.06f, 0.04f, 0.035f)};
    DS[5] = (dogStyle){0.80f, 0.82f, 0.5f, 0.15f, 0.25f, 0.045f, 0.2f, 0.11f, 0.22f, 0.125f, 0.13f, 0.058f, 0.085f, 0.48f, 0.06f, 0.024f, 1.0f, 0, 1, 3, 2, 1,
                       V(0.72f, 0.6f, 0.44f), V(0.84f, 0.77f, 0.65f), V(0.04f, 0.035f, 0.035f), V(0.03f, 0.03f, 0.03f)};
    DS[6] = (dogStyle){0.56f, 0.58f, 0.44f, 0.085f, 0.55f, 0.025f, 0.2f, 0.06f, 0.14f, 0.07f, 0.12f, 0.04f, 0.1f, 0.36f, 0.03f, 0.0f, 1.05f, 0, 1, 1, 5, 0,
                       V(0.66f, 0.4f, 0.17f), V(0.9f, 0.84f, 0.74f), V(0.5f, 0.3f, 0.12f), V(0.06f, 0.04f, 0.035f)};
    DS[7] = DS[2];
    DS[8] = (dogStyle){0.74f, 0.80f, 0.45f, 0.12f, 0.45f, 0.036f, 0.24f, 0.085f, 0.17f, 0.09f, 0.15f, 0.05f, 0.085f, 0.48f, 0.05f, 0.022f, 0.85f, 0, 0, 3, 3, 0,
                       V(0.11f, 0.1f, 0.12f), V(0.22f, 0.2f, 0.24f), V(0.04f, 0.035f, 0.045f), V(0.02f, 0.02f, 0.02f)};
    DS[9] = (dogStyle){0.74f, 0.80f, 0.45f, 0.12f, 0.45f, 0.036f, 0.24f, 0.085f, 0.17f, 0.09f, 0.15f, 0.05f, 0.085f, 0.48f, 0.05f, 0.022f, 0.85f, 0, 0, 3, 3, 0,
                       V(0.62f, 0.7f, 0.9f), V(0.92f, 0.95f, 1.0f), V(0.35f, 0.42f, 0.62f), V(0.05f, 0.05f, 0.08f)};
}
typedef struct {
    v3 chest, belly, rump, withers; v3 rc, rb, rr;   // body blobs + radii
    v3 S[2], E[2], W[2], P[2];   // front: shoulder elbow wrist paw
    v3 H[2], K[2], X[2], R[2];   // rear: hip knee hock paw
    v3 N0, Hc; float hpitch, hyaw;
    v3 T0, T1, T2, T3;
    v3 Wr[2], Ww[2];
    float chestBot, top;
} dogRig;
static v3 ik2(v3 A, v3 T, float l1, float l2, v3 hint) {
    v3 at = sub(T, A); float d = len(at); d = clampf(d, fabsf(l1 - l2) + 1e-3f, (l1 + l2) * 0.999f);
    v3 dir = norm(at);
    float a = (l1 * l1 - l2 * l2 + d * d) / (2 * d); float hh = sqrtf(fmaxf(l1 * l1 - a * a, 0));
    v3 perp = norm(sub(hint, mul(dir, dot(hint, dir))));
    return add(add(A, mul(dir, a)), mul(perp, hh));
}
// q: 0 walk phase 1 gait(0..1 walk, >1 run) 2 lie(0..1; >1 head down on paws) 3 head pitch(+down) 4 head yaw 5 jaw 6 tongue
//    7 tail wag 8 tail up 9 ears flat 10 eyes open 11 wing spread 12 body pitch(+nose up, leap) 13 body height offset (leap)
//    14 glow 15 body roll 16 blood 17 age(grey muzzle) 18 paddle(swim) 19 thin(ribs)
static void buildDogRig(const dogStyle *s, const float *q, dogRig *r) {
    float ph = q[0], gait = q[1], lie = clampf(q[2], 0, 1), swim = q[18];
    float Hw = s->Hw, Lb = s->Lb, cd = s->cd * Hw;
    float lower = lie * (Hw - cd * 1.05f - 0.035f);
    float bob = gait * 0.012f * Hw * sinf(ph * 2.0f) * (1 - lie);
    float dy = -lower + bob + q[13];
    r->top = Hw + dy;
    r->chest = V(0, Hw - cd * 0.52f + dy, Lb * 0.26f);   r->rc = V(s->cw, cd * 0.55f, Lb * 0.27f);
    r->belly = V(0, Hw - cd * 0.42f + dy + s->tuck * cd * 0.1f, -Lb * 0.02f); r->rb = V(s->cw * 0.82f, cd * 0.44f * (1 - 0.3f * s->tuck), Lb * 0.3f);
    r->rump = V(0, Hw - cd * 0.48f + dy, -Lb * 0.3f);    r->rr = V(s->cw * 0.95f, cd * 0.5f, Lb * 0.22f);
    r->withers = V(0, Hw - cd * 0.12f + dy, Lb * 0.24f);
    r->chestBot = Hw - cd * 1.07f + dy;
    float legPh[4] = {0.0f, 3.14159f, 3.14159f + 0.7f, 0.7f};
    float stride = 0.16f * Hw * fminf(gait, 1.0f) + 0.1f * Hw * fmaxf(gait - 1.0f, 0.0f);
    float liftH = 0.09f * Hw * fminf(gait, 1.5f);
    for (int i = 0; i < 2; i++) {
        float sg = i ? 1.f : -1.f;
        // ---- front
        v3 S = V(sg * s->cw * 0.72f, Hw - cd * 0.78f + dy, Lb * 0.40f);
        float fp = ph + legPh[i];
        v3 pawS = V(sg * s->cw * 0.62f, 0.0f, Lb * 0.42f + 0.02f + stride * sinf(fp));
        pawS.y += liftH * fmaxf(0, cosf(fp));
        if (swim > 0) { pawS = add(V(sg * s->cw * 0.7f, S.y - Hw * 0.45f, Lb * 0.45f), V(0, 0.08f * Hw * cosf(ph * 1.5f + i * 3.14f), 0.15f * Hw * sinf(ph * 1.5f + i * 3.14f))); }
        v3 pawL = V(sg * s->cw * 0.55f, 0.0f, Lb * 0.42f + Hw * 0.5f);
        v3 paw = mixv(pawS, pawL, lie);
        float ph_ = Hw * 0.09f;
        v3 wristT = add(paw, V(0, ph_ * (1 - lie * 0.6f) + s->legR * 0.6f, -0.012f - lie * Hw * 0.08f));
        // rest pose defines bone lengths: elbow just under chest, slightly behind the shoulder, forearm vertical
        v3 Er = V(S.x, (Hw - cd * 1.02f) + dy + lower, S.z - 0.07f * Hw);
        v3 Wr0 = V(S.x, ph_ + s->legR * 0.6f, Lb * 0.42f + 0.02f - 0.012f);
        v3 Sr = V(S.x, S.y + lower, S.z);
        float l1 = len(sub(Er, Sr)), l2 = len(sub(Wr0, Er));
        v3 E = ik2(S, wristT, l1, l2, V(0, -0.1f, -1.0f));
        r->S[i] = S; r->E[i] = E; r->W[i] = wristT; r->P[i] = add(paw, V(0, s->legR * 0.8f, 0.015f));
        // ---- rear
        v3 Hh = V(sg * s->cw * 0.72f, Hw - cd * 0.5f + dy, -Lb * 0.38f);
        float rp = ph + legPh[2 + i];
        v3 pawRS = V(sg * s->cw * 0.62f, 0.0f, -Lb * 0.42f + stride * sinf(rp));
        pawRS.y += liftH * fmaxf(0, cosf(rp));
        if (swim > 0) { pawRS = add(V(sg * s->cw * 0.7f, Hh.y - Hw * 0.5f, -Lb * 0.5f), V(0, 0.08f * Hw * cosf(ph * 1.5f + i * 3.14f + 1.5f), 0.15f * Hw * sinf(ph * 1.5f + i * 3.14f + 1.5f))); }
        v3 pawRL = V(sg * (s->cw * 0.95f + 0.02f), 0.0f, -Lb * 0.05f);
        v3 pawR = mixv(pawRS, pawRL, lie);
        v3 hockS = add(pawR, V(0, Hw * 0.24f, -0.045f * Hw / 0.6f));
        v3 hockL = add(pawRL, V(sg * 0.02f, Hw * 0.05f, -Lb * 0.42f));
        v3 hock = mixv(hockS, hockL, lie);
        v3 Hr = V(Hh.x, Hh.y + lower, Hh.z);
        v3 hockR0 = add(pawRS, V(0, Hw * 0.24f, -0.045f * Hw / 0.6f)); hockR0.y = Hw * 0.24f; hockR0.z = -Lb * 0.42f - 0.045f * Hw / 0.6f;
        v3 Kr = V(Hh.x, Hr.y - (Hr.y - hockR0.y) * 0.55f, Hr.z + 0.13f * Hw);
        float t1 = len(sub(Kr, Hr)), t2 = len(sub(hockR0, Kr));
        v3 K = ik2(Hh, hock, t1, t2, V(sg * lie * 0.8f, 0.1f, 1.0f));
        r->H[i] = Hh; r->K[i] = K; r->X[i] = hock; r->R[i] = add(pawR, V(0, s->legR * 0.8f, 0.015f));
    }
    // neck and head
    r->N0 = V(0, Hw - cd * 0.22f + dy, Lb * 0.40f);
    float nang = mixf(0.85f, 0.55f, lie) - q[3] * 0.6f + q[12] * 0.25f;
    float dn = clampf(q[2] - 1.0f, 0, 1);
    v3 nd = V(sinf(q[4]) * 0.35f, sinf(nang), cosf(nang));
    r->Hc = add(r->N0, mul(norm(nd), s->neckL));
    if (dn > 0) r->Hc = mixv(r->Hc, V(r->Hc.x, s->headW * 1.05f, Lb * 0.42f + Hw * 0.42f), dn);
    r->hpitch = q[3] * 0.65f - q[12] * 0.2f + dn * 0.25f; r->hyaw = q[4];
    // tail
    float wag = q[7], up = q[8];
    r->T0 = V(0, Hw - cd * 0.22f + dy, -Lb * 0.5f);
    v3 d1, d2, d3;
    if (s->tailT == 1) { d1 = V(0, 0.7f, -0.45f); d2 = V(0, 0.55f, 0.6f); d3 = V(0.15f, -0.2f, 0.7f); }
    else if (s->tailT == 2) { d1 = V(0, -0.45f, -0.55f); d2 = V(0, -0.85f, -0.2f); d3 = V(0, -0.5f, 0.35f); }
    else { d1 = V(0, -0.2f, -0.65f); d2 = V(0, -0.8f, -0.35f); d3 = V(0, -0.65f, -0.05f); }
    float tl = s->tailL / 3.0f;
    v3 a1 = rotY(rotX(norm(d1), -up), wag * 0.5f), a2 = rotY(rotX(norm(d2), -up * 1.3f), wag), a3 = rotY(rotX(norm(d3), -up * 1.4f), wag * 1.3f);
    if (lie > 0.5f) { float k = (lie - 0.5f) * 2; a2 = norm(mixv(a2, V(0.75f, -0.4f, 0.4f), k)); a3 = norm(mixv(a3, V(0.3f, -0.2f, 1.0f), k)); }
    r->T1 = add(r->T0, mul(a1, tl)); r->T2 = add(r->T1, mul(a2, tl)); r->T3 = add(r->T2, mul(a3, tl));
    if (r->T2.y < s->tailR) r->T2.y = s->tailR; if (r->T3.y < s->tailR * 0.5f) r->T3.y = s->tailR * 0.5f;
    // wings
    float sp = q[11];
    for (int i = 0; i < 2; i++) {
        float sg = i ? 1.f : -1.f;
        r->Wr[i] = V(sg * s->cw * 0.6f, Hw + dy - 0.02f, Lb * 0.2f);
        v3 folded = V(sg * 0.1f, 0.05f, -0.42f), spread = V(sg * 0.75f, 0.42f, -0.12f);
        r->Ww[i] = add(r->Wr[i], mul(mixv(folded, spread, sp), Hw / 0.8f));
    }
    // body pitch (leap) & roll
    float bp = q[12] * (1 - lie), br = q[15];
    if (fabsf(bp) > 1e-4f || fabsf(br) > 1e-4f) {
        v3 C = V(0, Hw * 0.6f + dy, 0);
#define BX(v) { v3 _q = sub(v, C); _q = rotX(_q, -bp); _q = rotZ(_q, br); v = add(_q, C); }
        BX(r->chest); BX(r->belly); BX(r->rump); BX(r->withers); BX(r->N0); BX(r->Hc); BX(r->T0); BX(r->T1); BX(r->T2); BX(r->T3);
        for (int i = 0; i < 2; i++) { BX(r->S[i]); BX(r->E[i]); BX(r->W[i]); BX(r->P[i]); BX(r->H[i]); BX(r->K[i]); BX(r->X[i]); BX(r->R[i]); BX(r->Wr[i]); BX(r->Ww[i]); }
#undef BX
    }
}
static inline v3 headLocal(const dogRig *r, v3 p) { v3 h = sub(p, r->Hc); h = rotY(h, -r->hyaw); h = rotX(h, r->hpitch); return h; }
static _Thread_local int gShadow = 0;
static float furDisp(const dogStyle *s, v3 p, float d, float legness) {
    if (gShadow) return d;
    if (s->coat == 0) return d;
    if (d > s->fur * 2.0f + 0.006f) return d;
    if (s->coat == 2) {
        v3 a1 = V(p.x * 70.0f, p.y * 14.0f, p.z * 70.0f), a2 = V(p.x * 70.0f, p.y * 50.0f, p.z * 16.0f);
        float n1 = vnoise(a1) * 0.7f + vnoise(mul(a1, 2.3f)) * 0.3f, n2_ = vnoise(a2) * 0.7f + vnoise(mul(a2, 2.3f)) * 0.3f;
        return d - s->fur * mixf(n2_, n1, legness);
    }
    if (s->coat == 3) {
        v3 a1 = V(p.x * 70.0f, p.y * 18.0f, p.z * 70.0f), a2 = V(p.x * 45.0f, p.y * 40.0f, p.z * 16.0f);
        float clump = vnoise(V(p.x * 11.0f, p.y * 11.0f, p.z * 7.0f));
        float n = clump * 0.65f + mixf(vnoise(a2), vnoise(a1), legness) * 0.35f;
        return d - s->fur * n;
    }
    return d;
}
static hit sdDog(v3 p, const dogStyle *s, const dogRig *r, const float *q) {
    hit h = {1e9f, M_NONE};
    // ---- torso
    float d = sdEll(sub(p, r->chest), r->rc);
    d = smin(d, sdEll(sub(p, r->belly), r->rb), 0.06f);
    d = smin(d, sdEll(sub(p, r->rump), r->rr), 0.06f);
    d = smin(d, sdEll(sub(p, r->withers), V(s->cw * 0.55f, s->Hw * 0.07f, s->Lb * 0.14f)), 0.05f);
    // shoulder blades & thighs (muscle masses)
    for (int i = 0; i < 2; i++) {
        d = smin(d, sdEll(sub(p, mixv(r->S[i], r->withers, 0.35f)), V(s->cw * 0.35f, s->cd * s->Hw * 0.35f, s->Lb * 0.12f)), 0.04f);
        v3 tc = mixv(r->H[i], r->K[i], 0.4f);
        d = smin(d, sdEll(sub(p, tc), V(s->cw * 0.42f, s->cd * s->Hw * 0.42f, s->Lb * 0.16f)), 0.04f);
    }
    // ribs hint when thin (old Argos)
    if (q[19] > 0.01f) d += q[19] * 0.004f * sstep(0.0f, 0.5f, sinf((p.z - r->chest.z) * 90.0f)) * sstep(r->rc.x * 0.6f, r->rc.x, fabsf(p.x));
    // neck
    v3 nEnd = add(r->Hc, mul(norm(sub(r->N0, r->Hc)), s->headL * 0.35f));
    float nd = sdRoundCone(p, r->N0, nEnd, s->neckR * (s->coat == 3 ? 1.5f : 1.25f), s->neckR * 0.8f);
    d = smin(d, nd, 0.05f);
    if (s->coat == 3) d = smin(d, sdEll(sub(p, mixv(r->N0, r->Hc, 0.35f)), V(s->cw * 1.05f, s->neckR * 1.6f, s->neckR * 1.5f)), 0.06f);
    float torso = d;
    // ---- legs
    float dl = 1e9f;
    for (int i = 0; i < 2; i++) {
        float lr = s->legR;
        float f = sdRoundCone(p, r->S[i], r->E[i], lr * 1.7f, lr * 1.15f);
        f = smin(f, sdRoundCone(p, r->E[i], r->W[i], lr * 1.1f, lr * 0.82f), 0.015f);
        f = smin(f, sdRoundCone(p, r->W[i], r->P[i], lr * 0.85f, lr * 0.8f), 0.012f);
        f = smin(f, sdEll(sub(p, add(r->P[i], V(0, -lr * 0.25f, lr * 0.5f))), V(lr * 1.15f, lr * 0.75f, lr * 1.45f)), 0.015f);
        dl = fminf(dl, f);
        float g = sdRoundCone(p, r->H[i], r->K[i], lr * 2.0f, lr * 1.2f);
        g = smin(g, sdRoundCone(p, r->K[i], r->X[i], lr * 1.15f, lr * 0.75f), 0.015f);
        g = smin(g, sdRoundCone(p, r->X[i], r->R[i], lr * 0.8f, lr * 0.78f), 0.01f);
        g = smin(g, sdEll(sub(p, add(r->R[i], V(0, -lr * 0.25f, lr * 0.5f))), V(lr * 1.1f, lr * 0.75f, lr * 1.4f)), 0.015f);
        dl = fminf(dl, g);
    }
    d = smin(d, dl, 0.035f);
    // ---- tail
    float dt = sdRoundCone(p, r->T0, r->T1, s->tailR * 1.25f, s->tailR);
    dt = smin(dt, sdRoundCone(p, r->T1, r->T2, s->tailR, s->tailR * 0.8f), 0.015f);
    dt = smin(dt, sdRoundCone(p, r->T2, r->T3, s->tailR * 0.8f, s->tailR * 0.3f), 0.015f);
    if (s->coat == 4) dt -= 0.025f * sstep(0.0f, -0.05f, p.y - mixf(r->T1.y, r->T3.y, 0.5f)) * 0.0f;
    d = smin(d, dt, 0.025f);
    float legness = sstep(r->chestBot + 0.03f, r->chestBot - 0.06f, p.y);
    d = furDisp(s, p, d, legness);
    // ---- head
    v3 hp = headLocal(r, p);
    float hL = s->headL, hW = s->headW;
    if (len(hp) - (hL + s->muzL + s->earS + 0.05f) < 0.05f) {
        float dh = sdEll(hp, V(hW, hW * 0.92f, hL * 0.55f));
        dh = smin(dh, sdEll(sub(hp, V(0, hW * 0.25f, -hL * 0.25f)), V(hW * 0.75f, hW * 0.6f, hL * 0.35f)), 0.03f);  // occiput
        for (int i = 0; i < 2; i++) { float sg = i ? 1.f : -1.f; // brows & cheeks
            dh = smin(dh, sdEll(sub(hp, V(sg * hW * 0.42f, hW * 0.5f, hL * 0.38f)), V(hW * 0.28f, hW * 0.12f, hW * 0.22f)), 0.015f);
            dh = smin(dh, sdEll(sub(hp, V(sg * hW * 0.45f, -hW * 0.35f, hL * 0.1f)), V(hW * 0.36f, hW * 0.38f, hL * 0.3f)), 0.025f);
        }
        v3 mA = V(0, -hW * 0.25f, hL * 0.3f), mB = V(0, -hW * 0.32f, hL * 0.32f + s->muzL);
        dh = smin(dh, sdRoundCone(hp, mA, mB, s->muzR * 1.0f, s->muzR * 0.72f), 0.02f);
        float jo = q[5];
        v3 jA = V(0, -hW * 0.55f, hL * 0.2f), jB = V(0, -hW * 0.45f - s->muzR * 0.55f - jo * hL * 0.25f, hL * 0.32f + s->muzL * 0.85f - jo * 0.01f);
        dh = smin(dh, sdRoundCone(hp, jA, jB, s->muzR * 0.75f, s->muzR * 0.45f), 0.015f);
        if (jo > 0.02f) {
            float dm = sdEll(sub(hp, V(0, -hW * 0.42f - s->muzR * 0.5f - jo * 0.015f, hL * 0.32f + s->muzL * 0.55f)), V(s->muzR * 0.9f, 0.004f + jo * 0.025f, s->muzL * 0.55f));
            dh = fmaxf(dh, -dm);
        }
        // eye sockets
        float eR = hW * 0.22f * s->eyeS;
        for (int i = 0; i < 2; i++) { float sg = i ? 1.f : -1.f;
            v3 ec = V(sg * hW * 0.5f, hW * 0.18f, hL * 0.47f);
            dh = fmaxf(dh, -sdSph(sub(hp, add(ec, V(0, 0, eR * 0.25f))), eR * 0.9f));
        }
        // ears
        for (int i = 0; i < 2; i++) {
            float sg = i ? 1.f : -1.f;
            v3 e = sub(hp, V(sg * hW * 0.55f, hW * 0.7f, -hL * 0.12f)); e.x *= sg;
            float es = s->earS, de;
            if (s->earT == 0) {
                e = rotX(e, q[9] * 1.1f); e = rotZ(e, 0.32f);
                float tt = clampf(e.y / (es * 1.25f), 0, 1);
                float ew = es * 0.42f * (1.0f - 0.85f * tt);
                de = sdEll(sub(e, V(0, es * 0.6f, 0)), V(fmaxf(ew, es * 0.08f), es * 0.66f, es * 0.1f));
                de = fmaxf(de, -sdEll(sub(e, V(0, es * 0.6f, es * 0.06f)), V(fmaxf(ew * 0.7f, 0.002f), es * 0.52f, es * 0.055f)));
            } else if (s->earT == 1) {
                e = rotX(e, 0.45f + q[9] * 0.5f); e = rotZ(e, 1.0f);
                de = sdEll(sub(e, V(0, es * 0.3f, 0)), V(es * 0.5f, es * 0.42f, es * 0.12f));
            } else {
                e = rotX(e, -0.15f + q[9] * 0.7f); e = rotZ(e, -0.2f);
                de = sdEll(sub(e, V(es * 0.22f, -es * 0.42f, 0.0f)), V(es * 0.14f, es * 0.7f, es * 0.42f));
                if (s->coat == 4) de -= 0.004f * vnoise(V(e.x * 40.0f, e.y * 120.0f, e.z * 40.0f));
            }
            dh = smin(dh, de, 0.012f);
        }
        { float fd = furDisp(s, hp, dh, 0); dh = mixf(dh, fd, 0.5f); }
        d = smin(d, dh, 0.035f);
        for (int i = 0; i < 2; i++) { float sg = i ? 1.f : -1.f;
            v3 ec = V(sg * hW * 0.5f, hW * 0.18f, hL * 0.47f);
            float op = clampf(q[10], 0.0f, 1.0f);
            float de = sdSph(sub(hp, ec), eR * 0.98f);
            // eyelids: when closing, cover eye with fur-coloured lid
            if (op < 0.98f) {
                float lid = fmaxf(sdSph(sub(hp, ec), eR * 0.88f), (hp.y - ec.y) - eR * (2.0f * op - 1.0f));
                U(&h, lid, M_FUR);
            }
            U(&h, de, M_EYE);
        }
        U(&h, sdEll(sub(hp, add(mB, V(0, s->muzR * 0.3f, s->muzR * 0.7f))), V(s->muzR * 0.62f, s->muzR * 0.42f, s->muzR * 0.38f)), M_NOSE);
        if (q[6] > 0.01f) {
            float t = q[6];
            v3 tA = V(0, -hW * 0.5f, hL * 0.32f + s->muzL * 0.55f);
            v3 tB = V(0, -hW * 0.62f - 0.06f * t * s->Hw, hL * 0.32f + s->muzL + 0.05f * t * s->Hw);
            float dtg = sdRoundCone(V(hp.x, (hp.y - tA.y) * 2.0f + tA.y, hp.z), tA, tB, s->muzR * 0.55f, s->muzR * 0.55f) / 2.0f;
            U(&h, dtg, M_TONGUE);
        }
    }
    // ---- wings: layered eagle wings (primaries, secondaries, coverts)
    if (s->wings) {
        for (int i = 0; i < 2; i++) {
            float sg = i ? 1.f : -1.f;
            v3 A = r->Wr[i], Bw = r->Ww[i];
            float sc = s->Hw / 0.8f;
            if (sdCap(p, A, Bw, 0.75f * sc) > 0.05f) continue;
            float sp = q[11];
            v3 dir = norm(sub(Bw, A));
            v3 back = norm(mixv(V(0, -0.05f, -1.0f), V(sg * 0.25f, -0.35f, -0.9f), sp));
            float dw = sdRoundCone(p, A, Bw, 0.05f * sc, 0.03f * sc);
            // coverts mass
            v3 cvc = add(A, add(mul(sub(Bw, A), 0.45f), mul(back, 0.1f * sc)));
            dw = smin(dw, sdEll(sub(p, cvc), V(0.11f * sc, 0.04f * sc, 0.17f * sc)), 0.04f);
            for (int layer = 0; layer < 2; layer++) {
                int nf = layer == 0 ? 10 : 8;
                for (int f = 0; f < nf; f++) {
                    float fa = (float)f / (nf - 1);
                    v3 base = add(A, mul(sub(Bw, A), 0.25f + 0.75f * fa));
                    float fan = (fa - 0.4f) * (0.35f + 0.9f * sp);
                    v3 fd = norm(add(back, add(mul(dir, fan), V(0, layer == 0 ? -0.05f : 0.03f, 0))));
                    float fl = (layer == 0 ? (0.26f + 0.24f * fa) : 0.18f + 0.08f * fa) * sc * (1.0f + 0.15f * sp);
                    v3 c = add(base, mul(fd, fl * 0.5f));
                    v3 upv = norm(cross(fd, dir)); if (dot(upv, V(0, 1, 0)) < 0) upv = mul(upv, -1);
                    v3 sdv = cross(upv, fd);
                    v3 l = sub(p, c); v3 ll = V(dot(l, sdv), dot(l, upv) - (layer == 0 ? -0.004f : 0.012f) * sc, dot(l, fd));
                    float tip = sstep(-fl * 0.1f, fl * 0.5f, ll.z);
                    float wdt = 0.045f * sc * (1.0f - 0.55f * tip);
                    dw = fminf(dw, sdEll(ll, V(wdt, 0.007f * sc, fl * 0.5f)));
                }
            }
            U(&h, dw * 0.85f, M_FEATHER);
        }
    }
    (void)torso;
    U(&h, d * (s->coat >= 2 ? 0.75f : 0.9f), M_FUR);
    return h;
}

// =====================================================================================
//                                     PEOPLE (toon)
// =====================================================================================
// q: 0 R-shoulder pitch 1 R-elbow 2 L-shoulder 3 L-elbow 4 leg swing 5 eyes 6 mouth 7 lean 8 held (0 none 1 sword 2 staff 3 hammer 4 vajra)
//    9 held angle 10 head turn 11 brow 12 R-abduct 13 L-abduct 14 kneel 15 head tilt down
typedef struct { v3 skin, beard, hair, cloth, cloth2, boot; int hat; float beardLen; int robe; float bulk; } charStyle;
static charStyle CS[64];
static void initChars(void) {
    // 0 Llywelyn prince
    CS[0] = (charStyle){V(0.86f, 0.6f, 0.45f), V(0.32f, 0.18f, 0.07f), V(0.34f, 0.19f, 0.08f), V(0.08f, 0.28f, 0.1f), V(0.6f, 0.06f, 0.05f), V(0.25f, 0.15f, 0.08f), 1, 0.16f, 0, 1.0f};
    // 1 Odysseus beggar
    CS[1] = (charStyle){V(0.8f, 0.55f, 0.4f), V(0.55f, 0.52f, 0.48f), V(0.45f, 0.42f, 0.4f), V(0.33f, 0.26f, 0.18f), V(0.25f, 0.2f, 0.14f), V(0.2f, 0.14f, 0.1f), 6, 0.35f, 1, 1.0f};
    // 2 Amirani (giant, chained)
    CS[2] = (charStyle){V(0.82f, 0.56f, 0.4f), V(0.08f, 0.06f, 0.05f), V(0.07f, 0.05f, 0.04f), V(0.35f, 0.22f, 0.12f), V(0.5f, 0.12f, 0.06f), V(0.2f, 0.12f, 0.07f), 7, 0.4f, 0, 1.25f};
    // 3 Yudhishthira
    CS[3] = (charStyle){V(0.62f, 0.4f, 0.26f), V(0.06f, 0.05f, 0.04f), V(0.05f, 0.04f, 0.035f), V(0.95f, 0.9f, 0.82f), V(0.95f, 0.55f, 0.1f), V(0.5f, 0.35f, 0.2f), 5, 0.14f, 1, 1.0f};
    // 4 Indra
    CS[4] = (charStyle){V(0.7f, 0.46f, 0.3f), V(0.05f, 0.04f, 0.03f), V(0.05f, 0.04f, 0.035f), V(0.85f, 0.6f, 0.12f), V(0.75f, 0.12f, 0.08f), V(0.6f, 0.45f, 0.1f), 8, 0.1f, 1, 1.1f};
    // 5 Aztec soul (glow)
    CS[5] = (charStyle){V(0.55f, 0.36f, 0.24f), V(0.05f, 0.04f, 0.03f), V(0.03f, 0.025f, 0.02f), V(0.85f, 0.8f, 0.7f), V(0.7f, 0.2f, 0.1f), V(0.3f, 0.2f, 0.1f), 0, 0.0f, 1, 1.0f};
    // 6 blacksmith
    CS[6] = (charStyle){V(0.8f, 0.55f, 0.4f), V(0.15f, 0.1f, 0.06f), V(0.12f, 0.08f, 0.05f), V(0.25f, 0.18f, 0.12f), V(0.15f, 0.1f, 0.07f), V(0.15f, 0.1f, 0.07f), 0, 0.3f, 0, 1.1f};
    // 7 Dharma (glowing)
    CS[7] = (charStyle){V(0.75f, 0.55f, 0.35f), V(0.9f, 0.85f, 0.7f), V(0.9f, 0.85f, 0.7f), V(1.0f, 0.92f, 0.7f), V(1.0f, 0.75f, 0.3f), V(1.0f, 0.8f, 0.4f), 5, 0.3f, 1, 1.05f};
    // 8 young Odysseus (hero)
    CS[8] = (charStyle){V(0.82f, 0.56f, 0.4f), V(0.25f, 0.15f, 0.07f), V(0.27f, 0.16f, 0.07f), V(0.55f, 0.1f, 0.08f), V(0.85f, 0.65f, 0.2f), V(0.3f, 0.2f, 0.1f), 0, 0.2f, 0, 1.0f};
    CS[9] = CS[0];
    CS[10] = (charStyle){V(0.85f, 0.6f, 0.48f), V(0.82f, 0.82f, 0.86f), V(0.8f, 0.8f, 0.85f), V(0.4f, 0.08f, 0.5f), V(0.95f, 0.65f, 0.08f), V(0.3f, 0.15f, 0.08f), 1, 0.5f, 1, 1.3f};
    CS[11] = (charStyle){V(0.9f, 0.68f, 0.55f), V(0.2f, 0.1f, 0.05f), V(0.25f, 0.12f, 0.05f), V(0.05f, 0.6f, 0.62f), V(0.95f, 0.7f, 0.1f), V(0.5f, 0.3f, 0.15f), 7, 0.0f, 1, 0.95f};
    CS[12] = (charStyle){V(0.85f, 0.6f, 0.4f), V(0.08f, 0.06f, 0.05f), V(0.08f, 0.06f, 0.05f), V(1.0f, 0.75f, 0.1f), V(0.9f, 0.1f, 0.12f), V(0.9f, 0.7f, 0.1f), 8, 0.08f, 1, 1.1f};
    CS[13] = (charStyle){V(0.08f, 0.24f, 0.85f), V(0.05f, 0.05f, 0.1f), V(0.03f, 0.03f, 0.06f), V(1.0f, 0.78f, 0.05f), V(0.95f, 0.35f, 0.05f), V(1.0f, 0.75f, 0.1f), 8, 0.0f, 1, 1.05f};
    CS[14] = (charStyle){V(0.7f, 0.48f, 0.32f), V(0.1f, 0.07f, 0.05f), V(0.08f, 0.06f, 0.04f), V(0.9f, 0.2f, 0.12f), V(0.85f, 0.15f, 0.1f), V(0.35f, 0.22f, 0.12f), 0, 0.0f, 0, 1.0f};
    CS[15] = CS[14]; CS[15].cloth = V(1.0f, 0.75f, 0.08f); CS[15].cloth2 = V(0.1f, 0.4f, 0.9f); CS[15].hat = 7; CS[15].robe = 1;
    CS[16] = (charStyle){V(1.0f, 0.82f, 0.65f), V(1.0f, 0.85f, 0.4f), V(1.0f, 0.85f, 0.35f), V(0.98f, 0.97f, 0.92f), V(1.0f, 0.75f, 0.1f), V(0.9f, 0.7f, 0.2f), 1, 0.15f, 1, 1.05f}; // Baldr
    CS[17] = (charStyle){V(0.95f, 0.6f, 0.15f), V(0.6f, 0.3f, 0.05f), V(0.75f, 0.35f, 0.05f), V(1.0f, 0.8f, 0.05f), V(0.9f, 0.2f, 0.1f), V(0.9f, 0.6f, 0.1f), 5, 0.0f, 0, 1.25f}; // Narasimha
    CS[18] = (charStyle){V(0.25f, 0.2f, 0.55f), V(0.05f, 0.05f, 0.1f), V(0.05f, 0.03f, 0.08f), V(0.6f, 0.05f, 0.1f), V(0.95f, 0.7f, 0.1f), V(0.2f, 0.1f, 0.1f), 0, 0.0f, 0, 1.3f}; // Namuchi
    CS[19] = (charStyle){V(0.9f, 0.7f, 0.55f), V(0.7f, 0.2f, 0.05f), V(0.75f, 0.2f, 0.05f), V(0.1f, 0.5f, 0.2f), V(0.05f, 0.05f, 0.05f), V(0.15f, 0.1f, 0.08f), 0, 0.12f, 1, 1.0f}; // Loki
    CS[20] = (charStyle){V(0.75f, 0.5f, 0.3f), V(0.05f, 0.05f, 0.05f), V(0.05f, 0.05f, 0.05f), V(0.98f, 0.95f, 0.85f), V(0.1f, 0.35f, 0.85f), V(0.9f, 0.7f, 0.2f), 9, 0.0f, 0, 1.1f}; // Ra
    CS[21] = (charStyle){V(0.78f, 0.55f, 0.35f), V(0.02f, 0.02f, 0.03f), V(0.02f, 0.02f, 0.03f), V(0.15f, 0.35f, 0.85f), V(1.0f, 0.75f, 0.1f), V(0.9f, 0.7f, 0.2f), 10, 0.0f, 1, 0.95f}; // Isis
    CS[22] = (charStyle){V(0.95f, 0.75f, 0.6f), V(0.45f, 0.25f, 0.1f), V(0.45f, 0.25f, 0.1f), V(0.15f, 0.6f, 0.2f), V(0.6f, 0.4f, 0.15f), V(0.35f, 0.2f, 0.1f), 0, 0.12f, 0, 1.0f}; // Lleu
    CS[23] = (charStyle){V(0.98f, 0.8f, 0.7f), V(0.95f, 0.8f, 0.4f), V(0.95f, 0.8f, 0.4f), V(0.55f, 0.85f, 0.55f), V(1.0f, 0.5f, 0.7f), V(0.5f, 0.35f, 0.2f), 11, 0.0f, 1, 0.92f}; // Blodeuwedd
    CS[24] = (charStyle){V(0.85f, 0.62f, 0.5f), V(0.05f, 0.04f, 0.04f), V(0.05f, 0.04f, 0.04f), V(0.55f, 0.08f, 0.1f), V(0.2f, 0.2f, 0.25f), V(0.2f, 0.12f, 0.08f), 0, 0.3f, 0, 1.1f}; // Gronw
    CS[25] = (charStyle){V(0.8f, 0.55f, 0.38f), V(0.05f, 0.04f, 0.04f), V(0.05f, 0.04f, 0.04f), V(0.75f, 0.08f, 0.12f), V(1.0f, 0.75f, 0.1f), V(0.9f, 0.7f, 0.1f), 5, 0.06f, 1, 1.25f}; // Hiranyakashipu
    for (int i = 26; i < 40; i++) CS[i] = CS[0];
    for (int i = 40; i < 48; i++) CS[i] = CS[0];
    CS[40] = (charStyle){V(0.74f, 0.48f, 0.3f), V(0.06f, 0.04f, 0.04f), V(0.06f, 0.04f, 0.04f), V(0.85f, 0.08f, 0.12f), V(1.0f, 0.72f, 0.08f), V(0.95f, 0.6f, 0.1f), 5, 0.06f, 0, 1.15f}; // King Trishanku: red + gold, trousers so the kicking legs read
    CS[52] = (charStyle){V(0.70f, 0.44f, 0.27f), V(0.035f, 0.025f, 0.035f), V(0.05f, 0.03f, 0.035f), V(0.02f, 0.20f, 0.85f), V(1.0f, 0.72f, 0.08f), V(0.95f, 0.6f, 0.1f), 5, 0.36f, 0, 1.15f};  // Nebuchadnezzar: lapis blue, long black curled beard
    CS[53] = (charStyle){V(0.66f, 0.42f, 0.26f), V(0.62f, 0.60f, 0.58f), V(0.5f, 0.48f, 0.46f), V(0.90f, 0.86f, 0.76f), V(0.80f, 0.08f, 0.07f), V(0.45f, 0.25f, 0.12f), 6, 0.30f, 0, 1.0f};     // Daniel: cream robe, red hood
    CS[54] = (charStyle){V(0.60f, 0.38f, 0.23f), V(0.05f, 0.03f, 0.03f), V(0.05f, 0.03f, 0.03f), V(1.0f, 0.42f, 0.04f), V(0.9f, 0.9f, 0.85f), V(0.45f, 0.25f, 0.12f), 15, 0.0f, 0, 1.05f};    // palace servant
    CS[46] = (charStyle){V(0.72f, 0.46f, 0.29f), V(0.30f, 0.27f, 0.30f), V(0.22f, 0.20f, 0.23f), V(0.42f, 0.07f, 0.62f), V(1.0f, 0.72f, 0.08f), V(0.95f, 0.6f, 0.1f), 5, 0.16f, 0, 1.15f};  // King Kakudmi: royal purple, greying beard
    CS[47] = (charStyle){V(0.80f, 0.52f, 0.34f), V(0.05f, 0.03f, 0.04f), V(0.05f, 0.03f, 0.04f), V(1.0f, 0.16f, 0.42f), V(1.0f, 0.72f, 0.08f), V(0.95f, 0.6f, 0.1f), 11, 0.0f, 0, 0.98f};    // Revati: pink, long hair, flowers
    CS[48] = (charStyle){V(0.95f, 0.50f, 0.30f), V(0.96f, 0.96f, 0.96f), V(0.96f, 0.96f, 0.96f), V(0.95f, 0.93f, 0.86f), V(1.0f, 0.42f, 0.04f), V(0.95f, 0.6f, 0.1f), 8, 0.42f, 0, 1.1f};    // Brahma: white beard, extra heads
    CS[49] = (charStyle){V(0.93f, 0.74f, 0.60f), V(0.05f, 0.03f, 0.03f), V(0.05f, 0.03f, 0.03f), V(0.05f, 0.30f, 0.90f), V(1.0f, 0.72f, 0.08f), V(0.95f, 0.6f, 0.1f), 1, 0.0f, 0, 1.25f};    // Balarama: fair, blue, strong
    CS[50] = (charStyle){V(0.62f, 0.40f, 0.25f), V(0.05f, 0.03f, 0.03f), V(0.05f, 0.03f, 0.03f), V(1.0f, 0.42f, 0.04f), V(0.9f, 0.9f, 0.85f), V(0.45f, 0.25f, 0.12f), 0, 0.0f, 0, 1.1f};      // villagers
    CS[51] = (charStyle){V(0.75f, 0.50f, 0.33f), V(0.9f, 0.9f, 0.9f), V(0.9f, 0.9f, 0.9f), V(0.03f, 0.55f, 0.50f), V(0.9f, 0.9f, 0.85f), V(0.45f, 0.25f, 0.12f), 15, 0.3f, 0, 1.0f};
    CS[41] = (charStyle){V(0.62f, 0.38f, 0.22f), V(0.42f, 0.42f, 0.48f), V(0.36f, 0.36f, 0.42f), V(1.0f, 0.42f, 0.04f), V(0.55f, 0.16f, 0.05f), V(0.5f, 0.28f, 0.12f), 14, 0.42f, 0, 1.0f};  // the angry sage (Vishvamitra): saffron, grey beard, topknot
    CS[42] = (charStyle){V(0.8f, 0.55f, 0.38f), V(0.96f, 0.96f, 0.96f), V(0.96f, 0.96f, 0.96f), V(0.93f, 0.92f, 0.86f), V(0.55f, 0.2f, 0.6f), V(0.5f, 0.28f, 0.12f), 15, 0.5f, 0, 1.0f};    // the calm guru (Vasishtha): white, bald, long white beard
    CS[43] = (charStyle){V(0.85f, 0.58f, 0.38f), V(0.06f, 0.04f, 0.05f), V(0.06f, 0.04f, 0.05f), V(0.08f, 0.2f, 0.85f), V(1.0f, 0.72f, 0.08f), V(0.95f, 0.6f, 0.1f), 8, 0.0f, 0, 1.2f};       // Indra: royal blue
    CS[44] = (charStyle){V(0.9f, 0.34f, 0.2f), V(0.5f, 0.08f, 0.03f), V(0.5f, 0.08f, 0.03f), V(0.45f, 0.08f, 0.6f), V(1.0f, 0.72f, 0.08f), V(0.95f, 0.6f, 0.1f), 8, 0.2f, 0, 1.1f};          // Agni: red skin, purple
    CS[45] = (charStyle){V(0.3f, 0.62f, 0.75f), V(0.05f, 0.15f, 0.25f), V(0.05f, 0.15f, 0.25f), V(0.05f, 0.55f, 0.32f), V(1.0f, 0.72f, 0.08f), V(0.95f, 0.6f, 0.1f), 8, 0.0f, 0, 1.1f};     // Varuna: sea skin, green
    CS[36] = (charStyle){V(0.88f, 0.65f, 0.5f), V(0.06f, 0.04f, 0.04f), V(0.06f, 0.04f, 0.04f), V(0.5f, 0.1f, 0.55f), V(1.0f, 0.75f, 0.1f), V(0.9f, 0.7f, 0.2f), 10, 0.0f, 1, 0.95f}; // Queen Jezebel
    CS[37] = (charStyle){V(0.98f, 0.82f, 0.7f), V(0.05f, 0.04f, 0.04f), V(0.05f, 0.04f, 0.04f), V(0.98f, 0.96f, 0.92f), V(0.9f, 0.12f, 0.12f), V(0.9f, 0.7f, 0.2f), 9, 0.0f, 1, 0.92f}; // Amaterasu
    CS[38] = (charStyle){V(0.9f, 0.7f, 0.56f), V(0.08f, 0.08f, 0.12f), V(0.08f, 0.08f, 0.12f), V(0.15f, 0.2f, 0.45f), V(0.75f, 0.75f, 0.8f), V(0.15f, 0.15f, 0.2f), 7, 0.25f, 0, 1.15f}; // Susanoo
    CS[39] = (charStyle){V(0.92f, 0.3f, 0.15f), V(1.0f, 0.55f, 0.05f), V(1.0f, 0.6f, 0.05f), V(1.0f, 0.55f, 0.08f), V(1.0f, 0.85f, 0.15f), V(0.7f, 0.25f, 0.08f), 7, 0.12f, 1, 1.1f};    // Agni

    CS[26] = (charStyle){V(0.9f, 0.68f, 0.55f), V(0.96f, 0.96f, 0.98f), V(0.95f, 0.95f, 0.97f), V(0.98f, 0.97f, 0.93f), V(1.0f, 0.75f, 0.12f), V(0.85f, 0.65f, 0.2f), 1, 0.55f, 1, 1.25f}; // Zeus
    CS[27] = (charStyle){V(0.72f, 0.48f, 0.32f), V(0.12f, 0.07f, 0.04f), V(0.12f, 0.07f, 0.04f), V(0.45f, 0.28f, 0.15f), V(0.3f, 0.18f, 0.1f), V(0.25f, 0.15f, 0.08f), 0, 0.32f, 0, 1.3f};  // Hephaestus
    CS[28] = (charStyle){V(0.95f, 0.75f, 0.62f), V(0.25f, 0.13f, 0.06f), V(0.3f, 0.16f, 0.07f), V(0.85f, 0.65f, 0.2f), V(0.15f, 0.35f, 0.85f), V(0.7f, 0.5f, 0.15f), 12, 0.0f, 1, 0.95f}; // Athena
    CS[29] = (charStyle){V(0.88f, 0.66f, 0.55f), V(0.75f, 0.75f, 0.78f), V(0.7f, 0.7f, 0.74f), V(0.5f, 0.1f, 0.08f), V(0.35f, 0.35f, 0.4f), V(0.25f, 0.15f, 0.08f), 13, 0.5f, 1, 1.15f}; // Odin
    CS[30] = (charStyle){V(0.78f, 0.56f, 0.4f), V(0.12f, 0.09f, 0.07f), V(0.12f, 0.09f, 0.07f), V(0.55f, 0.35f, 0.2f), V(0.95f, 0.9f, 0.78f), V(0.35f, 0.22f, 0.12f), 0, 0.38f, 1, 1.05f}; // Paul
    CS[31] = (charStyle){V(0.82f, 0.6f, 0.43f), V(0.1f, 0.07f, 0.05f), V(0.15f, 0.1f, 0.06f), V(0.95f, 0.92f, 0.82f), V(0.15f, 0.45f, 0.85f), V(0.45f, 0.3f, 0.15f), 0, 0.0f, 0, 0.85f}; // Eutychus
    CS[32] = (charStyle){V(0.62f, 0.42f, 0.28f), V(0.95f, 0.95f, 0.93f), V(0.95f, 0.95f, 0.93f), V(1.0f, 0.55f, 0.1f), V(0.98f, 0.96f, 0.9f), V(0.4f, 0.25f, 0.12f), 7, 0.42f, 1, 1.05f}; // sage (Kahoda)
    CS[33] = (charStyle){V(0.78f, 0.55f, 0.38f), V(0.06f, 0.05f, 0.04f), V(0.06f, 0.05f, 0.04f), V(0.1f, 0.25f, 0.75f), V(1.0f, 0.75f, 0.1f), V(0.9f, 0.7f, 0.1f), 5, 0.08f, 1, 1.15f}; // King Yuvanashva
    CS[34] = (charStyle){V(0.66f, 0.46f, 0.3f), V(0.06f, 0.05f, 0.04f), V(0.06f, 0.05f, 0.04f), V(1.0f, 0.6f, 0.15f), V(0.98f, 0.96f, 0.9f), V(0.4f, 0.25f, 0.12f), 7, 0.0f, 1, 0.85f}; // young Ashtavakra
    CS[35] = (charStyle){V(0.86f, 0.62f, 0.48f), V(0.55f, 0.55f, 0.58f), V(0.5f, 0.5f, 0.53f), V(0.85f, 0.8f, 0.7f), V(0.6f, 0.15f, 0.12f), V(0.35f, 0.22f, 0.12f), 6, 0.4f, 1, 1.0f};  // listener / sleeping sage
}
// distance to a quadratic bezier (a, control b, c); *tt = position along it
static float bezD(v3 p, v3 A, v3 B, v3 C, float *tt) {
    v3 a = sub(B, A), b = add(sub(A, mul(B, 2)), C), c = mul(a, 2), d = sub(A, p);
    float bb = dot(b, b); if (bb < 1e-5f) { v3 pa = sub(p, A), ba = sub(C, A); float h = clampf(dot(pa, ba) / fmaxf(dot(ba, ba), 1e-9f), 0, 1); *tt = h; return len(sub(pa, mul(ba, h))); }
    float kk = 1.0f / bb, kx = kk * dot(a, b), ky = kk * (2 * dot(a, a) + dot(d, b)) / 3.0f, kz = kk * dot(d, a);
    float P = ky - kx * kx, P3 = P * P * P, Q = kx * (2 * kx * kx - 3 * ky) + kz, hh = Q * Q + 4 * P3, best = 1e9f;
    float ts[2]; int n = 1;
    if (hh >= 0) { hh = sqrtf(hh); float x0 = (hh - Q) * 0.5f, x1 = (-hh - Q) * 0.5f; ts[0] = clampf(cbrtf(x0) + cbrtf(x1) - kx, 0, 1); }
    else { float z = sqrtf(-P), v = acosf(clampf(Q / (P * z * 2.0f), -1, 1)) / 3.0f, m = cosf(v), nn = sinf(v) * 1.732050808f; ts[0] = clampf((m + m) * z - kx, 0, 1); ts[1] = clampf((-nn - m) * z - kx, 0, 1); n = 2; }
    for (int i = 0; i < n; i++) { v3 e = add(d, mul(add(c, mul(b, ts[i])), ts[i])); float l = dot(e, e); if (l < best) { best = l; *tt = ts[i]; } }
    return sqrtf(best);
}
static inline float tube(v3 p, v3 A, v3 B, v3 C, float r0, float rm, float r1) {
    float t; float d = bezD(p, A, B, C, &t); float u = 1 - t; return d - (u * u * r0 + 2 * u * t * rm + t * t * r1);
}
// Fluid body (ids >= 40), driven by 3D joint points from rig.py (spring-in-spring on x, y, z) plus twist springs.
// q0/q1 wrist twist R/L, q2/q3 foot twist R/L, q4 chest twist; q32.. elbow,hand R,L; q44.. knee,ankle R,L; q56 neck, q59 belly
static inline v3 qv(const float *q, int i) { return V(q[i], q[i + 1], q[i + 2]); }
static inline float hose(v3 a, v3 b, float rest) { return sqrtf(clampf(rest / fmaxf(len(sub(b, a)), 0.01f), 0.6f, 1.45f)); }   // stretched limbs get thinner
static v3 fluidBody(v3 p, const float *q, const charStyle *c, hit *h) {
    float bk = c->bulk, hy = 0.75f;
    v3 A = V(0, hy, 0), N = qv(q, 56), B = qv(q, 59);
    float bx = N.x / 0.34f, bz = N.z / 0.34f;
    float torso = tube(p, A, B, N, 0.235f * bk, 0.36f * bk, 0.17f * bk);
    v3 up = norm(sub(N, B)), sd0 = norm(V(up.y, -up.x, 0)), side = add(mul(sd0, cosf(q[4])), mul(cross(up, sd0), sinf(q[4])));
    float cloth = torso;
    for (int s = -1; s <= 1; s += 2) {                                  // baggy trousers, cuffed ankles, curled slippers
        int i = s < 0 ? 44 : 50; float hw = -0.5f * q[4];
        v3 H0 = V(0.115f * s * bk * cosf(hw), hy - 0.03f, -0.115f * s * bk * sinf(hw)), K = qv(q, i), F = qv(q, i + 3);
        cloth = smin(cloth, fminf(sdRoundCone(p, H0, K, 0.14f * bk, 0.112f * bk), sdRoundCone(p, K, F, 0.108f * bk, 0.078f * bk)), 0.05f);   // two solid bones, a real knee
        v3 dn = norm(sub(F, K)), f0 = V(sinf(s < 0 ? q[2] : q[3]), 0, cosf(s < 0 ? q[2] : q[3]));
        v3 fw = sub(f0, mul(dn, dot(f0, dn))); fw = len(fw) < 0.05f ? V(0, 1, 0) : norm(fw);
        U(h, sdSph(sub(p, F), 0.092f * bk), M_CLOTH2);
        v3 an = add(F, mul(dn, 0.07f)), ball = add(add(F, mul(dn, 0.10f)), mul(fw, 0.17f)), tip = add(F, mul(fw, 0.28f));
        float sh = smin(sdRoundCone(p, an, ball, 0.078f, 0.086f), sdRoundCone(p, ball, tip, 0.078f, 0.02f), 0.05f);
        U(h, sh, M_BOOT);
    }
    float skin = sdCap(p, N, add(N, mul(up, 0.16f)), 0.085f);
    for (int s = -1; s <= 1; s += 2) {
        int i = s < 0 ? 32 : 38; float tw = s < 0 ? q[0] : q[1];
        v3 S = add(add(N, mul(side, 0.20f * s * bk)), mul(up, -0.05f)), E = qv(q, i), D = qv(q, i + 3);
        cloth = smin(cloth, sdRoundCone(p, S, E, 0.128f * bk, 0.092f * bk), 0.05f);        // upper arm: one solid sleeve
        U(h, sdSph(sub(p, E), 0.098f * bk), M_CLOTH2);                                      // cuff marks the elbow
        skin = fminf(skin, sdRoundCone(p, E, D, 0.082f, 0.06f));                            // forearm hinges from it
        v3 hd = norm(sub(D, E)), ref = fabsf(hd.z) < 0.9f ? V(0, 0, 1) : V(0, 1, 0);
        v3 u1 = norm(cross(hd, ref)), u2 = cross(hd, u1), th = add(mul(u1, cosf(tw) * s), mul(u2, sinf(tw))), nm = cross(hd, th);
        v3 pc = add(D, mul(hd, 0.085f)), l = sub(p, pc);                  // flat mitten: the twist can be seen
        float palm = sdEll(V(dot(l, hd), dot(l, th), dot(l, nm)), V(0.115f, 0.095f, 0.058f));
        float thumb = sdCap(p, add(D, mul(th, 0.055f)), add(add(D, mul(th, 0.15f)), mul(hd, 0.07f)), 0.034f);
        skin = smin(skin, smin(palm, thumb, 0.035f), 0.04f);
        U(h, sdSph(sub(p, D), 0.07f), M_GOLD);
        if (q[13] > 0.03f) for (int k = -1; k <= 2; k++) {              // nails grown into claws (q13 = length)
            float o = -0.03f * k + 0.015f, g = q[13]; v3 a = add(add(pc, mul(hd, 0.085f)), mul(th, o * 1.9f)), b = add(add(a, mul(hd, 0.13f * g)), mul(nm, 0.02f * g)), e = add(add(a, mul(hd, 0.23f * g)), mul(nm, 0.10f * g * s));
            U(h, tube(p, a, b, e, 0.021f, 0.018f, 0.004f), PM(P_YELLOW)); }
    }
    U(h, cloth, M_CLOTH); U(h, skin, M_SKIN);
    { v3 w = add(A, mul(sub(B, A), 0.18f)); v3 wp = rotZ(sub(p, w), 0.25f * bx);
      U(h, sdTorus(wp, 0.262f * bk, 0.045f), M_CLOTH2);
      v3 kn = add(w, V(0.13f, 0, 0.25f * bk)); U(h, sdSph(sub(p, kn), 0.07f), M_CLOTH2);
      for (int i = 0; i < 2; i++) { float l = 0.42f + 0.1f * i; v3 dr = norm(V(q[28] + 0.18f * (i ? 1 : -1), q[29], 0.35f));
        v3 m = add(kn, V(dr.x * l * 0.3f + 0.05f * sinf(gtime * 11.0f + i * 2.0f), -0.05f * (1 - fabsf(dr.y)) + dr.y * l * 0.5f, 0.12f)), e = add(kn, mul(dr, l));
        e.x += 0.05f * sinf(gtime * 11.0f + i * 2.0f - 1.3f); U(h, tube(p, kn, m, e, 0.045f, 0.045f, 0.075f), M_CLOTH2); } }
    U(h, sdTorus(sub(p, add(N, V(0, 0, 0.02f))), 0.13f * bk, 0.035f), M_GOLD);
    v3 hc = add(N, mul(up, 0.36f)); v3 hp = sub(p, hc);
    hp = rotY(hp, -q[4] * 0.5f); hp = rotZ(hp, 0.55f * bx); hp = rotX(hp, -0.55f * bz);
    return hp;
}
// five-point crown, readable as a crown from any side, even upside down; origin at the bottom of its band
static void sdCrownFl(v3 cr, hit *h) {
    float r = len2(cr.x, cr.z);
    float band = len2(fmaxf(fabsf(r - 0.25f) - 0.02f, 0), fmaxf(fabsf(cr.y - 0.06f) - 0.06f, 0)) - 0.012f;
    float d = band;
    for (int i = 0; i < 5; i++) {
        float a = 1.5708f + i * 1.25664f, t = i == 0 ? 0.33f : (i == 1 || i == 4 ? 0.27f : 0.22f);
        v3 base = V(0.25f * cosf(a), 0.11f, 0.25f * sinf(a)), tip = V(0.31f * cosf(a), 0.11f + t, 0.31f * sinf(a));
        d = fminf(d, sdRoundCone(cr, base, tip, 0.075f, 0.014f));
        d = fminf(d, sdSph(sub(cr, tip), 0.04f));
    }
    U(h, d, M_GOLD);
    U(h, sdSph(sub(cr, V(0, 0.07f, 0.28f)), 0.055f), M_GEM);
}
static hit sdCharacter(v3 p, const float *q, int id) {
    hit h = {1e9f, M_NONE};
    int fl = id >= 40; float sq = 1.0f; v3 hpF = p;
    if (fl) { float sy = 1.0f + q[22], sx = 1.0f / sqrtf(sy); sq = fminf(sy, sx); p = V(p.x / sx, (p.y - 0.95f) / sy + 0.95f, p.z / sx); hpF = fluidBody(p, q, &CS[id], &h); }
    const charStyle *c = &CS[id];
    float bk = c->bulk;
    float kneel = q[14];
    float hipY = 0.75f * (1 - 0.45f * kneel);
    // legs / robe
    if (fl) {} else if (c->robe) {
        float sk = sdRoundCone(p, V(0, hipY + 0.05f, 0), V(0, 0.08f, 0.0f), 0.27f * bk, 0.36f * bk);
        sk = fmaxf(sk, -p.y + 0.06f);
        U(&h, sk, M_CLOTH);
        float sw = q[4];
        for (int s = -1; s <= 1; s += 2) { float a = sw * s; U(&h, sdBox(sub(p, V(0.12f * s, 0.05f, 0.05f + sinf(a) * 0.2f)), V(0.08f, 0.05f, 0.13f), 0.04f), M_BOOT); }
    } else {
        float sw = q[4];
        for (int s = -1; s <= 1; s += 2) {
            float a = sw * s;
            v3 hip = V(0.13f * s * bk, hipY, 0);
            v3 knee, foot;
            if (kneel > 0.01f) { knee = V(0.15f * s * bk, 0.12f, 0.28f * kneel); foot = V(0.15f * s * bk, 0.08f, -0.25f * kneel); }
            else { knee = add(hip, V(0, -cosf(a) * hipY * 0.45f, sinf(a) * hipY * 0.45f)); foot = add(hip, V(0, -cosf(a) * hipY * 0.9f, sinf(a) * hipY * 0.9f)); }
            U(&h, fminf(sdCap(p, hip, knee, 0.1f * bk), sdCap(p, knee, foot, 0.09f * bk)), M_CLOTH);
            U(&h, sdBox(sub(p, add(foot, V(0, -0.02f, 0.05f))), V(0.08f, 0.05f, 0.13f), 0.04f), M_BOOT);
        }
    }
    v3 u = sub(p, V(0, hipY, 0)); u = rotX(u, -q[7]); u = add(u, V(0, hipY, 0));
    float tY = hipY;
    if (!fl) U(&h, sdRoundCone(u, V(0, tY, 0), V(0, tY + 0.55f, 0), 0.27f * bk, 0.31f * bk), (id == 13 || id == 17 || id == 18 || id == 20) ? M_SKIN : M_CLOTH);
    if (q[16] > 0.01f) U(&h, sdEll(sub(u, V(0, tY + 0.2f + 0.04f * q[16], 0.06f * bk + 0.16f * q[16])), V((0.26f + 0.08f * q[16]) * bk, 0.24f + 0.08f * q[16], (0.2f + 0.24f * q[16]) * bk)), M_CLOTH); // belly
    if (id == 20 || id == 21 || id == 25 || id == 33) U(&h, fmaxf(sdEll(sub(u, V(0, tY + 0.52f, 0.02f)), V(0.36f * bk, 0.12f, 0.3f * bk)), -(u.y - tY - 0.45f)), M_GOLD); // broad collar
    if (!fl) U(&h, sdTorus(sub(u, V(0, tY + 0.05f, 0)), 0.27f * bk, 0.04f), M_CLOTH2);
    if (id == 3 || id == 7 || id == 13) { // sash across chest (angavastra)
        v3 a = rotZ(sub(u, V(0, tY + 0.3f, 0)), 0.6f);
        U(&h, fmaxf(sdTorus(rotX(a, 1.5708f), 0.3f * bk, 0.035f), -1.0f), M_CLOTH2);
    }
    if (id == 4 || id == 12 || id == 28) { // gold breastplate
        U(&h, sdEll(sub(u, V(0, tY + 0.35f, 0.08f)), V(0.3f * bk, 0.25f, 0.26f)), M_GOLD);
    }
    if (id == 0 || id == 8) { // cape
        v3 cp = sub(u, V(0, tY + 0.2f, -0.28f * bk));
        float cw = 0.3f + 0.1f * clampf(-cp.y, 0, 1);
        U(&h, fmaxf(sdBox(cp, V(cw, 0.55f, 0.015f), 0.01f), cp.y - 0.42f), M_CLOTH2);
    }
    if (id == 1) { // ragged cloak
        v3 cp = sub(u, V(0, tY + 0.15f, -0.05f));
        float rag = gShadow ? 0.0f : 0.04f * vnoise(V(p.x * 12.0f, p.y * 3.0f, p.z * 12.0f));
        U(&h, fmaxf(sdRoundCone(cp, V(0, 0.45f, 0), V(0, -0.6f, 0), 0.3f, 0.42f) - rag, -(cp.y + 0.55f + rag * 4.0f)) * 0.6f, M_CLOTH2);
    }
    if (id == 6 || id == 27) U(&h, sdBox(sub(u, V(0, tY + 0.05f, 0.29f)), V(0.2f, 0.32f, 0.015f), 0.01f), M_BOOT); // apron
    // head
    v3 hc = V(0, tY + 0.92f, 0);
    v3 hp = sub(u, hc); if (fl) hp = hpF; hp = rotY(hp, -q[10]); hp = rotX(hp, -q[15]);
    float hr = 0.34f;
    if (len(sub(hp, V(0, 0.1f, 0))) - 0.85f < h.d) {
        U(&h, sdSph(hp, hr), M_SKIN);
        U(&h, sdSph(sub(V(fabsf(hp.x), hp.y, hp.z), V(0.33f, -0.02f, 0)), 0.07f), M_SKIN);
        U(&h, sdSph(sub(hp, V(0, -0.03f, 0.33f)), 0.06f), M_SKIN);
        float op = clampf(q[5], 0.06f, 1.0f);
        for (int s = -1; s <= 1; s += 2) {
            if (fl) { // big white eyes, moving pupils, thick bendy brows
                v3 w = sub(hp, V(0.115f * s, 0.075f, 0.265f)); float ow = clampf(q[5], 0.05f, 1.4f);
                if (ow > 0.25f) U(&h, sdEll(w, V(0.088f, 0.112f * ow, 0.07f)), PM(P_WHITE));
                if (ow > 0.25f) { v3 pp = sub(w, V(0.03f * q[30] - 0.012f * s, 0.045f * q[31] * ow, 0.0f)); U(&h, fmaxf(len2(pp.x, pp.y) - 0.044f, fabsf(sdEll(w, V(0.088f, 0.112f * ow, 0.07f))) - 0.006f), M_EYE); }
                else U(&h, sdCap(w, V(-0.075f, 0, 0.05f), V(0.075f, 0, 0.05f), 0.016f), M_HAIR);
                float an = q[11] * 0.45f * s; v3 bb = sub(hp, V(0.12f * s, 0.215f + 0.05f * fmaxf(ow - 0.8f, 0), 0.265f)), dx = V(0.085f * cosf(an), -0.085f * sinf(an), -0.02f);
                U(&h, tube(bb, mul(dx, -1), V(0, 0.05f, 0.03f), V(dx.x, dx.y, -0.02f), 0.018f, 0.032f, 0.018f), M_HAIR);
                continue; }
            v3 e = sub(hp, V(0.12f * s, 0.07f, 0.29f));
            U(&h, sdEll(e, V(0.055f, 0.075f * op, 0.04f)), M_EYE);
            if (op > 0.4f) U(&h, sdSph(sub(e, V(0.018f, 0.025f, 0.035f)), 0.016f), M_WHITE);
            float ang = q[11] * 0.5f * s;
            v3 b = rotZ(sub(hp, V(0.12f * s, 0.17f, 0.3f)), ang);
            U(&h, sdCap(b, V(-0.06f, 0, 0), V(0.06f, 0, 0), 0.022f), M_HAIR);
        }
        float mo = q[6];
        float bl = c->beardLen + (fl ? 0.30f * q[12] : 0);
        if (bl > 0.01f) {
            v3 bp = sub(hp, V(0, -0.2f - bl * 0.35f, 0.17f));
            float db = sdEll(bp, V(0.27f, 0.17f + bl * 0.45f, 0.18f));
            db = fmaxf(db, hp.y + 0.02f);
            db = fminf(db, sdEll(sub(V(fabsf(hp.x), hp.y, hp.z), V(0.1f, -0.08f, 0.31f)), V(0.09f, 0.03f, 0.03f)));
            if (mo > 0.02f) db = fmaxf(db, -sdEll(sub(hp, V(0, -0.17f, 0.31f)), V(0.08f, 0.02f + 0.08f * mo, 0.12f)));
            if (id == 52 && !gShadow) db -= 0.012f * sinf(bp.x * 42.0f) * sinf(bp.y * 38.0f + 1.5f * sinf(bp.x * 21.0f)) * (1 - 0.7f * clampf(q[12], 0, 1));
            if (id == 2 && !gShadow) db -= 0.03f * vnoise(mul(hp, 18.0f));
            U(&h, db, M_BEARD);
        }
        if (mo > 0.02f) U(&h, sdEll(sub(hp, V(0, -0.17f, 0.25f)), V(0.07f, 0.015f + 0.07f * mo, 0.06f)), M_MOUTH);
        float dhair = fmaxf(sdSph(sub(hp, V(0, 0.03f, -0.03f)), hr + 0.03f), -(hp.y - 0.05f));
        dhair = fmaxf(dhair, hp.z - 0.12f + 0.3f * fmaxf(hp.y - 0.2f, 0));
        if (id == 17) { // lion head for Narasimha: big mane + muzzle
            float mane = sdSph(sub(hp, V(0, 0.02f, -0.1f)), hr + 0.2f);
            mane = fmaxf(mane, hp.z - 0.12f);
            if (!gShadow) mane -= 0.05f * vnoise(mul(hp, 9.0f));
            U(&h, mane * 0.8f, M_HAIR);
            U(&h, sdEll(sub(hp, V(0, -0.1f, 0.3f)), V(0.2f, 0.14f, 0.14f)), PM(P_HFACE));
            U(&h, sdEll(sub(hp, V(0, -0.03f, 0.42f)), V(0.07f, 0.045f, 0.04f)), PM(P_DARK));
            for (int s = -1; s <= 1; s += 2) U(&h, sdSph(sub(hp, V(0.22f * s, 0.3f, -0.02f)), 0.08f), M_HAIR);
            for (int s = -1; s <= 1; s += 2) U(&h, sdRoundCone(hp, V(0.06f * s, -0.18f, 0.38f), V(0.06f * s, -0.27f, 0.37f), 0.022f, 0.006f), PM(P_WHITE));
        }
        if (id == 18) { // demon horns + fangs
            for (int s = -1; s <= 1; s += 2) {
                v3 a0 = V(0.18f * s, 0.22f, 0.0f), a1 = V(0.32f * s, 0.45f, -0.05f), a2 = V(0.28f * s, 0.65f, -0.15f);
                U(&h, smin(sdCap(hp, a0, a1, 0.06f), sdCap(hp, a1, a2, 0.035f), 0.03f), PM(P_SAND));
                U(&h, sdRoundCone(hp, V(0.06f * s, -0.17f, 0.32f), V(0.06f * s, -0.27f, 0.31f), 0.025f, 0.006f), PM(P_WHITE));
            }
        }
        if (c->hat == 9) { // Ra: glowing sun disc above the head
            U(&h, dhair, M_HAIR);
            U(&h, fmaxf(sdSph(sub(hp, V(0, 0.62f, -0.05f)), 0.3f), fabsf(hp.z + 0.05f) - 0.06f), PM(P_SUN));
            U(&h, sdTorus(sub(hp, V(0, 0.3f, 0)), 0.3f, 0.03f), M_GOLD);
        } else if (c->hat == 10) { // Egyptian black bob with straight bangs
            float bob = fmaxf(sdBox(sub(hp, V(0, -0.02f, -0.06f)), V(0.4f, 0.36f, 0.36f), 0.08f), -sdBox(sub(hp, V(0, -0.12f, 0.3f)), V(0.3f, 0.26f, 0.2f), 0.04f));
            U(&h, bob, M_HAIR);
            U(&h, sdTorus(sub(hp, V(0, 0.22f, 0)), 0.36f, 0.025f), M_GOLD);
        } else if (c->hat == 11) { // long hair + flower crown
            float wh = fmaxf(sdSph(sub(hp, V(0, 0.02f, -0.08f)), hr + 0.06f), hp.z - 0.12f);
            wh = fminf(wh, sdRoundCone(hp, V(0, 0.0f, -0.2f), V(0, -0.6f, -0.22f), 0.26f, 0.18f));
            U(&h, wh, M_HAIR);
            for (int k = 0; k < 9; k++) { float a = k * 0.698f; v3 fp = sub(hp, V(0.33f * cosf(a), 0.24f, 0.33f * sinf(a)));
                U(&h, sdSph(fp, 0.055f), PM(k % 3 == 0 ? P_PINK : (k % 3 == 1 ? P_WHITE : P_YELLOW))); }
        } else if (c->hat == 1) { // circlet
            if (fl) { float wh = fmaxf(sdSph(sub(hp, V(0, 0.03f, -0.05f)), hr + 0.055f), hp.z - 0.14f + 0.35f * fmaxf(hp.y - 0.2f, 0)); wh = fminf(wh, sdRoundCone(hp, V(0, 0.0f, -0.18f), V(0, -0.34f, -0.2f), 0.24f, 0.17f)); U(&h, wh, M_HAIR); } else
            U(&h, dhair, M_HAIR);
            v3 cr = sub(hp, V(0, 0.22f, -0.01f)); float r = len2(cr.x, cr.z);
            float dc = len2(fmaxf(fabsf(r - (fl ? 0.345f : 0.3f)) - 0.015f, 0), fmaxf(fabsf(cr.y) - (fl ? 0.045f : 0.03f), 0)) - 0.006f;
            U(&h, dc, M_GOLD);
        } else if (c->hat == 5 || c->hat == 8) { // Indian mukut crown
            U(&h, dhair, M_HAIR);
            if (fl && q[19] > 0.5f) { U(&h, fmaxf(sdSph(sub(hp, V(0, 0.02f, -0.02f)), hr + 0.028f), -(hp.y - 0.12f)), M_HAIR); U(&h, tube(hp, V(0, 0.34f, 0), V(0.02f, 0.46f, 0), V(0.09f, 0.5f, 0.02f), 0.03f, 0.03f, 0.006f), M_HAIR); } else {
            if (fl && c->hat == 5) sdCrownFl(sub(hp, V(0, 0.24f, -0.02f)), &h); else {
            v3 cr = sub(hp, V(0, 0.2f, -0.02f));
            float tall = c->hat == 8 ? 0.42f : 0.3f;
            float dc = sdRoundCone(cr, V(0, 0, 0), V(0, tall, 0), 0.3f, 0.1f);
            dc = fmaxf(dc, -cr.y);
            dc = fminf(dc, sdSph(sub(cr, V(0, tall + 0.05f, 0)), 0.07f));
            float a = atan2f(cr.z, cr.x);
            dc -= 0.012f * fmaxf(0, sinf(a * 10.0f)) * sstep(0.0f, 0.1f, cr.y);
            U(&h, dc, M_GOLD);
            U(&h, sdSph(sub(cr, V(0, 0.1f, 0.28f)), 0.04f), M_GEM); } }
            // earrings
            U(&h, sdTorus(rotZ(sub(V(fabsf(hp.x), hp.y, hp.z), V(0.36f, -0.12f, 0)), 1.5708f), 0.04f, 0.012f), M_GOLD);
        } else if (c->hat == 14) { // sage: piled topknot
            U(&h, dhair, M_HAIR);
            U(&h, sdRoundCone(hp, V(0, 0.3f, -0.06f), V(0, 0.44f, -0.08f), 0.19f, 0.15f), M_HAIR);
            U(&h, sdTorus(sub(hp, V(0, 0.4f, -0.06f)), 0.185f, 0.035f), M_CLOTH2);
        } else if (c->hat == 15) { // bald on top, hair round the sides
            U(&h, fmaxf(fmaxf(sdSph(sub(hp, V(0, 0.02f, -0.04f)), hr + 0.05f), hp.y - 0.06f), hp.z - 0.05f), M_HAIR);
        } else if (c->hat == 6) { // hood
            float hood = fmaxf(sdSph(sub(hp, V(0, 0.05f, -0.04f)), hr + 0.06f), hp.z - 0.2f + 0.25f * fmaxf(hp.y, 0));
            hood = fmaxf(hood, -sdSph(sub(hp, V(0, 0.0f, 0.1f)), hr - 0.02f));
            U(&h, hood, M_CLOTH2);
            U(&h, dhair, M_HAIR);
        } else if (c->hat == 7) { // wild long hair
            float wh = fmaxf(sdSph(sub(hp, V(0, 0.02f, -0.08f)), hr + 0.09f), hp.z - 0.1f);
            wh = fminf(wh, sdRoundCone(hp, V(0, 0.0f, -0.2f), V(0, -0.55f, -0.25f), 0.25f, 0.15f));
            if (!gShadow) wh -= 0.04f * vnoise(mul(hp, 14.0f));
            U(&h, wh, M_HAIR);
        } else if (c->hat == 12) { // Greek helmet with a red crest, hair falling behind
            float lh = fminf(fmaxf(sdSph(sub(hp, V(0, 0.0f, -0.1f)), hr + 0.05f), hp.z - 0.05f), sdRoundCone(hp, V(0, -0.05f, -0.22f), V(0, -0.55f, -0.26f), 0.24f, 0.16f));
            U(&h, lh, M_HAIR);
            float helm = fmaxf(sdSph(sub(hp, V(0, 0.06f, -0.02f)), hr + 0.06f), -(hp.y + 0.02f - 0.25f * fmaxf(-hp.z, 0)));
            helm = fmaxf(helm, -sdBox(sub(hp, V(0, -0.12f, 0.36f)), V(0.2f, 0.22f, 0.2f), 0.05f));
            helm = fminf(helm, sdBox(sub(hp, V(0, 0.02f, 0.38f)), V(0.03f, 0.1f, 0.03f), 0.01f));
            U(&h, helm, M_GOLD);
            U(&h, fmaxf(sdEll(sub(hp, V(0, 0.46f, -0.08f)), V(0.05f, 0.18f, 0.36f)), -(hp.y - 0.32f)), PM(P_RED));
        } else if (c->hat == 13) { // Odin: wide-brimmed traveller's hat + eye patch over the right eye
            U(&h, dhair, M_HAIR);
            v3 hb = sub(hp, V(0, 0.2f, 0)); float rr = len2(hb.x, hb.z);
            U(&h, len2(fmaxf(rr - 0.58f, 0), fabsf(hb.y + 0.02f * rr) - 0.015f) - 0.01f, M_CLOTH2);
            U(&h, sdRoundCone(hb, V(0, 0, 0), V(0.02f, 0.32f, -0.05f), 0.3f, 0.12f), M_CLOTH2);
            U(&h, sdEll(sub(hp, V(-0.12f, 0.07f, 0.32f)), V(0.085f, 0.09f, 0.03f)), PM(P_DARK));
            U(&h, sdTorus(rotX(sub(hp, V(0, 0.09f, 0.02f)), 0.25f), hr + 0.005f, 0.012f), PM(P_DARK));
        } else U(&h, dhair, M_HAIR);
    }
    if (fl && len(sub(hp, V(0, 0.1f, 0))) - 1.5f < h.d) {
        if (q[12] > 0.03f) {                                            // hair like eagle feathers: overlapping rows round the back of the head and down the back
            float g = q[12], a = atan2f(hp.x, -hp.z), rr = len2(hp.x, hp.z);
            float base = fmaxf(sdSph(sub(hp, V(0, 0.04f, -0.05f)), hr + 0.05f), hp.z - 0.13f + 0.4f * fmaxf(hp.y - 0.2f, 0)); base = fminf(base, sdRoundCone(hp, V(0, 0, -0.14f), V(0, -0.75f * g, -0.30f), 0.27f, 0.16f)); U(&h, base, M_HAIR);
            for (int r = 0; r < 5; r++) { float n = r & 1 ? 0.21f : 0.0f, k = clampf(roundf((a - n) / 0.42f), -4 - (r == 0), 4), aa = k * 0.42f + n, y0 = 0.36f - 0.21f * r * (0.55f + 0.45f * g), R = 0.26f + 0.07f * fminf(r, 2) + 0.02f * r;
                for (int d = -1; d <= 1; d++) { float ak = aa + d * 0.42f; if (fabsf(ak) > (r < 2 ? 2.0f : 1.55f)) continue;
                    v3 out = V(sinf(ak), 0, -cosf(ak)), root = V(R * out.x, y0, R * out.z - 0.04f), tip = V((R + 0.20f * g) * out.x, y0 - 0.34f * g, (R + 0.20f * g) * out.z - 0.05f), ax = norm(sub(tip, root)), L = sub(hp, root); float ln = len(sub(tip, root)), t = clampf(dot(L, ax) / ln, 0, 1);
                    v3 sd = V(cosf(ak), 0, sinf(ak)), nn = cross(ax, sd); float w = 0.082f * sqrtf(fmaxf(0.02f, sinf(3.1416f * powf(t, 0.7f)))) * fminf(1, g * 1.6f), u = dot(L, sd), v = dot(L, nn), e = dot(L, ax) - t * ln;
                    float f = sqrtf(powf(fmaxf(fabsf(u) - w, 0), 2) + v * v + e * e) - 0.017f; U(&h, f * 0.8f, fabsf(u) < 0.010f ? PM(P_SAND) : (r & 1 ? PM(P_BARK) : M_HAIR)); } }
            (void)rr; }
        if (q[17] > 0.03f) for (int i = 0; i < 5; i++) { float x = (i - 2) * 0.035f, g = q[17]; U(&h, tube(hp, V(x, -0.17f, 0.30f), V(x * 2.2f + 0.04f * sinf(gtime * 9.0f), -0.16f - 0.02f * i, 0.42f + 0.03f * (i & 1)), V(x * 4.0f + 0.16f * g * (i & 1 ? 1 : -1), -0.26f - 0.07f * g, 0.44f), 0.016f, 0.014f, 0.004f), PM(P_GREEN)); }
        if (q[18] > 0.03f) { v3 l = mul(sub(hp, V(0.02f, 0.30f, -0.02f)), 1 / q[18]); U(&h, sdRoundCone(l, V(0, 0, 0), V(0, 0.36f, 0), 0.155f, 0.015f) * q[18] * 0.9f, fmodf(l.y * 9.0f + l.x * 3.0f + 20.0f, 2.0f) < 1 ? PM(P_PINK) : PM(P_YELLOW)); U(&h, (sdSph(sub(l, V(0, 0.40f, 0)), 0.06f)) * q[18], PM(P_WHITE)); }
    }
    if (id == 48 && len(sub(hp, V(0, 0.1f, 0))) - 1.2f < h.d) for (int s = -1; s <= 1; s += 2) {
        v3 l = rotY(sub(hp, V(0.40f * s, 0.0f, -0.10f)), -0.95f * s); float ow = clampf(q[5], 0.05f, 1.4f);
        U(&h, sdSph(l, 0.29f), M_SKIN); U(&h, sdSph(sub(l, V(0, -0.03f, 0.28f)), 0.05f), M_SKIN);
        for (int e = -1; e <= 1; e += 2) { v3 w = sub(l, V(0.10f * e, 0.07f, 0.23f));
            if (ow > 0.25f) { U(&h, sdEll(w, V(0.07f, 0.09f * ow, 0.055f)), PM(P_WHITE)); U(&h, fmaxf(len2(w.x + 0.01f * e, w.y) - 0.036f, fabsf(sdEll(w, V(0.07f, 0.09f * ow, 0.055f))) - 0.006f), M_EYE); }
            else U(&h, sdCap(w, V(-0.06f, 0, 0.04f), V(0.06f, 0, 0.04f), 0.014f), M_EYE); }
        float db = fmaxf(sdEll(sub(l, V(0, -0.3f, 0.14f)), V(0.22f, 0.3f, 0.15f)), l.y + 0.03f);
        if (q[6] > 0.02f) { db = fmaxf(db, -sdEll(sub(l, V(0, -0.15f, 0.27f)), V(0.07f, 0.02f + 0.07f * q[6], 0.1f))); U(&h, sdEll(sub(l, V(0, -0.15f, 0.21f)), V(0.06f, 0.015f + 0.06f * q[6], 0.05f)), M_MOUTH); }
        U(&h, db, M_BEARD);
        U(&h, fmaxf(sdRoundCone(l, V(0, 0.18f, -0.02f), V(0, 0.46f, -0.02f), 0.25f, 0.08f), -(l.y - 0.16f)), M_GOLD);
    }
    if (fl) { h.d *= sqrtf(sq) * 0.95f; return h; }
    // arms
    for (int s = -1; s <= 1; s += 2) {
        float a = (s < 0) ? q[0] : q[2], bnd = (s < 0) ? q[1] : q[3];
        v3 S = V(0.38f * s * bk, tY + 0.5f, 0);
        float abd = 0.15f + (s < 0 ? q[12] : q[13]);
        v3 d1 = norm(V(abd * s, -cosf(a), sinf(a)));
        v3 E = add(S, mul(d1, 0.33f));
        float b = a + bnd;
        v3 d2 = norm(V((0.08f + (s < 0 ? q[12] : q[13]) * 0.6f) * s, -cosf(b), sinf(b)));
        v3 Hd = add(E, mul(d2, 0.3f));
        U(&h, sdCap(u, S, E, 0.095f * bk), ((id == 2 || id == 6 || id >= 12) && id != 14 && id != 15 && id != 16 && id != 19 && id != 21 && id != 22 && id != 23 && id != 24) ? M_SKIN : M_CLOTH);
        U(&h, sdCap(u, E, Hd, 0.085f * bk), M_SKIN);
        U(&h, sdSph(sub(u, Hd), 0.1f * bk), M_SKIN);
        U(&h, sdSph(sub(u, S), 0.13f * bk), (id == 4 || id == 12 || id == 13) ? M_GOLD : M_CLOTH2);
        if (id == 3 || id == 4 || id == 7 || id == 12 || id == 13) U(&h, sdTorus(rotX(sub(u, add(E, mul(d2, 0.22f))), 0.0f), 0.09f * bk, 0.02f), M_GOLD); // bangles approx
        int wt = (int)(q[8] + 0.5f);
        if (s < 0 && wt > 0) {
            float cc = b + q[9];
            v3 uu = V(0, -cosf(cc), sinf(cc)), vv = V(0, sinf(cc), cosf(cc));
            v3 rel = sub(u, Hd); v3 pw = V(rel.x, dot(rel, uu), dot(rel, vv));
            if (wt == 1) { // sword
                U(&h, sdBox(sub(pw, V(0, 0.65f, 0)), V(0.035f, 0.55f, 0.008f), 0.003f), M_STEEL);
                U(&h, sdBox(sub(pw, V(0, 0.1f, 0)), V(0.16f, 0.02f, 0.025f), 0.008f), M_GOLD);
                U(&h, sdCyl(pw, 0.1f, 0.03f), M_BOOT);
            } else if (wt == 2) { // staff
                U(&h, sdCap(pw, V(0, -0.9f, 0), V(0, 0.55f, 0), 0.03f), M_WOOD);
            } else if (wt == 3) { // smith hammer
                U(&h, sdCyl(sub(pw, V(0, 0.15f, 0)), 0.22f, 0.025f), M_WOOD);
                U(&h, sdBox(sub(pw, V(0, 0.4f, 0)), V(0.12f, 0.055f, 0.055f), 0.01f), M_IRON);
            } else if (wt == 5) { // Kronos' sickle (harpe)
                U(&h, sdCap(pw, V(0, -0.15f, 0), V(0, 0.75f, 0), 0.03f), M_WOOD);
                v3 bl = sub(pw, V(0, 0.62f, 0.0f)); float rr = len2(bl.y, bl.z - 0.32f);
                float sk = fmaxf(fabsf(rr - 0.34f) - 0.045f * sstep(-0.3f, 0.3f, bl.y + 0.0f) - 0.012f, fabsf(bl.x) - 0.015f);
                sk = fmaxf(sk, -bl.y); U(&h, sk, M_STEEL);
            } else if (wt == 7) { // spear
                U(&h, sdCap(pw, V(0, -1.0f, 0), V(0, 1.2f, 0), 0.03f), M_WOOD);
                U(&h, sdEll(sub(pw, V(0, 1.38f, 0)), V(0.07f, 0.22f, 0.02f)), M_STEEL);
            } else if (wt == 8) { // mistletoe dart
                U(&h, sdCap(pw, V(0, 0.0f, 0), V(0, 0.9f, 0), 0.025f), M_WOOD);
                for (int i = 0; i < 4; i++) { float a = i * 1.57f; v3 l = sub(pw, V(0.09f * cosf(a), 0.15f, 0.09f * sinf(a))); U(&h, sdEll(l, V(0.07f, 0.04f, 0.07f)), PM(P_GRASS)); }
                for (int i = 0; i < 3; i++) U(&h, sdSph(sub(pw, V(0.05f * (i - 1), 0.22f, 0.05f)), 0.035f), PM(P_WHITE));
            } else if (wt == 9) { // handful of sea foam
                for (int i = 0; i < 5; i++) U(&h, sdSph(sub(pw, V(0.08f * cosf(i * 1.3f), 0.12f + 0.05f * (i % 2), 0.08f * sinf(i * 1.3f))), 0.09f), PM(P_CLOUD));
            } else if (wt == 6) { // clay pot
                U(&h, sdEll(sub(pw, V(0, 0.18f, 0.0f)), V(0.13f, 0.11f, 0.13f)), PM(P_ROCKB));
            } else if (wt == 10) { // labrys: double-headed axe
                U(&h, sdCap(pw, V(0, -0.2f, 0), V(0, 0.85f, 0), 0.03f), M_WOOD);
                for (int k = -1; k <= 1; k += 2) {
                    v3 bl = sub(pw, V(0.0f, 0.72f, 0.2f * k)); float rr = len2(bl.y, bl.z);
                    float blade = fmaxf(fmaxf(rr - 0.2f, fabsf(bl.x) - 0.018f), -bl.z * k - 0.02f);
                    U(&h, blade, M_STEEL);
                }
            } else if (wt == 11) { // golden cup with glowing water
                v3 cp = sub(pw, V(0, 0.12f, 0.0f));
                float cup = fmaxf(sdRoundCone(cp, V(0, -0.08f, 0), V(0, 0.08f, 0), 0.05f, 0.09f), -sdRoundCone(cp, V(0, -0.04f, 0), V(0, 0.12f, 0), 0.04f, 0.08f));
                U(&h, fminf(cup, sdCyl(sub(cp, V(0, -0.13f, 0)), 0.02f, 0.06f)), M_GOLD);
                U(&h, fmaxf(sdCyl(sub(cp, V(0, 0.04f, 0)), 0.012f, 0.075f), 0.0f - 1.0f), PM(P_EYEGLOW));
            } else if (wt == 12) { // scroll
                U(&h, sdBox(sub(pw, V(0, 0.1f, 0.06f)), V(0.2f, 0.005f, 0.14f), 0.003f), PM(P_CLOTHW));
                for (int k = -1; k <= 1; k += 2) U(&h, sdCyl(rotZ(sub(pw, V(0.2f * k, 0.1f, 0.06f)), 0.0f), 0.15f, 0.025f), PM(P_TRUNK));
            } else if (wt == 4) { // vajra
                U(&h, sdCyl(pw, 0.08f, 0.03f), M_GOLD);
                for (int k = -1; k <= 1; k += 2) U(&h, sdRoundCone(pw, V(0, 0.08f * k, 0), V(0, 0.28f * k, 0), 0.07f, 0.01f), M_GOLD);
            }
        }
    }
    if (id == 13) { // two rear arms raised: discus (right) + conch (left)
        for (int s = -1; s <= 1; s += 2) {
            v3 S = V(0.33f * s * bk, tY + 0.48f, -0.08f);
            v3 E = add(S, V(0.22f * s, 0.12f, -0.05f));
            v3 Hd = add(E, V(0.05f * s, 0.28f, 0.0f));
            U(&h, sdCap(u, S, E, 0.085f * bk), M_SKIN); U(&h, sdCap(u, E, Hd, 0.075f * bk), M_SKIN); U(&h, sdSph(sub(u, Hd), 0.09f * bk), M_SKIN);
            U(&h, sdTorus(sub(u, add(E, V(0.03f * s, 0.2f, 0))), 0.08f * bk, 0.018f), M_GOLD);
            v3 ob = sub(u, add(Hd, V(0, 0.22f, 0)));
            if (s > 0) {
                v3 dq = rotZ(ob, gtime * 6.0f); float r = len2(dq.x, dq.y);
                float a = atan2f(dq.y, dq.x); float teeth = 0.02f * fmaxf(0, sinf(a * 16.0f));
                float dd = fmaxf(fmaxf(r - 0.19f - teeth, 0.08f - r), fabsf(dq.z) - 0.018f);
                dd = fminf(dd, fmaxf(r - 0.05f, fabsf(dq.z) - 0.03f));
                U(&h, dd, M_GOLD);
            } else {
                v3 cq = rotZ(ob, -0.4f);
                float dcn = sdRoundCone(cq, V(0, -0.1f, 0), V(0, 0.14f, 0), 0.09f, 0.02f);
                dcn -= 0.012f * fmaxf(0, sinf(atan2f(cq.z, cq.x) * 3.0f + cq.y * 40.0f));
                U(&h, dcn, PM(P_CONCH));
            }
        }
    }
    return h;
}

// =====================================================================================
//                                       PROPS
// =====================================================================================
// chain from A to B (world-local via obj), link count n, link thickness th, sag
static hit sdChain(v3 p, v3 A, v3 B, int n, float linkR, float th, float sag) {
    hit h = {1e9f, M_NONE};
    v3 ab = sub(B, A); float L = len(ab);
    // bounding: two capsules along the sagging curve
    v3 M1 = add(mixv(A, B, 0.25f), V(0, -sag * 0.75f, 0)), M2 = add(mixv(A, B, 0.5f), V(0, -sag, 0)), M3 = add(mixv(A, B, 0.75f), V(0, -sag * 0.75f, 0));
    float bd = fminf(fminf(sdCap(p, A, M1, 0.0f), sdCap(p, M1, M2, 0.0f)), fminf(sdCap(p, M2, M3, 0.0f), sdCap(p, M3, B, 0.0f))) - (linkR * 1.6f + th + 0.03f * sag + 0.02f);
    if (bd > 0.05f) { h.d = bd; h.m = M_NONE; return h; }
    float best = 1e9f;
    v3 dir = norm(ab);
    v3 side = norm(cross(dir, V(0, 1, 0))); if (len(cross(dir, V(0, 1, 0))) < 1e-3f) side = V(1, 0, 0);
    for (int k = 0; k < n; k++) {
        float t = (k + 0.5f) / n;
        v3 c = add(mixv(A, B, t), V(0, -sag * 4.0f * t * (1 - t), 0));
        if (len(sub(p, c)) - (linkR * 1.5f + th) > best) continue;
        float t2 = (k + 1.5f) / n, t0 = (k - 0.5f) / n;
        v3 c2 = add(mixv(A, B, t2), V(0, -sag * 4.0f * t2 * (1 - t2), 0)), c0 = add(mixv(A, B, t0), V(0, -sag * 4.0f * t0 * (1 - t0), 0));
        v3 fd = norm(sub(c2, c0));
        v3 up = (k & 1) ? side : norm(cross(fd, side));
        v3 sd = norm(cross(up, fd));
        v3 l = sub(p, c); v3 ll = V(dot(l, sd), dot(l, up), dot(l, fd));
        float lz = fmaxf(fabsf(ll.z) - linkR * 0.45f, 0.0f);
        float dd = len2(len2(ll.x, lz) - linkR, ll.y) - th;
        best = fminf(best, dd);
    }
    h.d = best; h.m = M_IRON; return h;
}
static hit sdCradle(v3 p, float tip) {
    hit h = {1e9f, M_NONE};
    p = rotZ(sub(p, V(0, 0.0f, 0)), tip);
    float d = sdBox(sub(p, V(0, 0.32f, 0)), V(0.3f, 0.17f, 0.48f), 0.03f);
    d = fmaxf(d, -sdBox(sub(p, V(0, 0.42f, 0)), V(0.25f, 0.17f, 0.43f), 0.02f));
    for (int s = -1; s <= 1; s += 2) { // rockers
        v3 r = sub(p, V(0, 0.42f, 0.38f * s));
        d = fminf(d, fmaxf(fabsf(len2(r.x, r.y) - 0.45f) - 0.03f, fmaxf(fabsf(r.z) - 0.025f, r.y + 0.28f)));
    }
    U(&h, d, M_WOOD);
    U(&h, sdEll(sub(p, V(0, 0.38f, 0)), V(0.24f, 0.1f, 0.4f)), M_BLANKET);
    return h;
}
static hit sdBaby(v3 p) {
    hit h = {1e9f, M_NONE};
    U(&h, sdEll(p, V(0.13f, 0.1f, 0.22f)), M_BLANKET);
    U(&h, sdSph(sub(p, V(0, 0.04f, 0.22f)), 0.085f), M_SKIN);
    return h;
}
static hit sdAnvil(v3 p) {
    hit h = {1e9f, M_NONE};
    float d = sdBox(sub(p, V(0, 0.62f, 0)), V(0.34f, 0.07f, 0.16f), 0.02f);
    d = fminf(d, sdBox(sub(p, V(0, 0.42f, 0)), V(0.12f, 0.15f, 0.1f), 0.02f));
    d = fminf(d, sdBox(sub(p, V(0, 0.15f, 0)), V(0.26f, 0.12f, 0.17f), 0.03f));
    d = fminf(d, sdRoundCone(p, V(0.33f, 0.64f, 0), V(0.62f, 0.66f, 0), 0.07f, 0.01f));
    U(&h, d, M_IRON);
    U(&h, sdBox(sub(p, V(0, -0.15f, 0)), V(0.35f, 0.18f, 0.3f), 0.03f), M_WOOD);
    return h;
}
static hit sdChariot(v3 p) {
    hit h = {1e9f, M_NONE};
    float d = sdBox(sub(p, V(0, 0.6f, 0)), V(0.75f, 0.06f, 0.55f), 0.04f);           // floor
    float wall = sdBox(sub(p, V(0, 0.95f, 0.35f)), V(0.75f, 0.35f, 0.18f), 0.06f);   // front wall
    wall = fmaxf(wall, -sdBox(sub(p, V(0, 1.05f, 0.25f)), V(0.65f, 0.4f, 0.18f), 0.04f));
    d = fminf(d, wall);
    d = fminf(d, sdRoundCone(p, V(0, 0.95f, 0.55f), V(0, 1.55f, 1.35f), 0.07f, 0.03f)); // curled prow
    U(&h, d, M_GOLD);
    for (int s = -1; s <= 1; s += 2) {
        v3 w = sub(p, V(0.82f * s, 0.55f, -0.05f)); v3 wr = V(w.y, w.x, w.z);
        float dw = sdTorus(V(wr.y, wr.x, wr.z), 0.5f, 0.045f);
        dw = fminf(dw, sdTorus(V(wr.y * 0.0f + w.x, w.y, w.z), 0.5f, 0.045f));
        v3 ww = V(w.y, w.x, w.z); // wheel in yz plane: torus axis x
        dw = len2(len2(w.y, w.z) - 0.5f, w.x) - 0.045f;
        float a = atan2f(w.z, w.y), sec = 6.2831853f / 8.0f, k = roundf(a / sec), aa = a - k * sec;
        float rr = len2(w.y, w.z);
        float spoke = fmaxf(len2(rr * sinf(aa), w.x) - 0.022f, rr - 0.5f);
        dw = fminf(dw, spoke);
        dw = fminf(dw, len2(fmaxf(rr - 0.09f, 0), fmaxf(fabsf(w.x) - 0.06f, 0)) - 0.01f);
        (void)ww;
        U(&h, dw, M_GOLD);
    }
    // canopy poles + roof
    for (int sx = -1; sx <= 1; sx += 2) for (int sz = -1; sz <= 1; sz += 2) U(&h, sdCap(p, V(0.65f * sx, 0.65f, 0.4f * sz), V(0.65f * sx, 3.1f, 0.4f * sz), 0.03f), M_GOLD);
    U(&h, fmaxf(sdSph(sub(p, V(0, 2.85f, 0)), 0.95f), -(p.y - 3.1f)), M_CLOTH2);
    U(&h, sdSph(sub(p, V(0, 4.05f, 0)), 0.09f), M_GOLD);
    return h;
}
static hit sdBundle(v3 p) {
    hit h = {1e9f, M_NONE};
    float d = sdEll(sub(p, V(0, 0.45f, 0)), V(0.38f, 0.45f, 0.36f));
    d = smin(d, sdSph(sub(p, V(0, 0.95f, 0.02f)), 0.2f), 0.08f);
    if (!gShadow) d -= 0.01f * vnoise(mul(p, 20.0f));
    U(&h, d, M_BLANKET);
    for (int k = 0; k < 4; k++) U(&h, sdTorus(sub(p, V(0, 0.2f + k * 0.2f, 0)), 0.36f - 0.06f * (k == 3), 0.018f), M_WOOD);
    return h;
}
static hit sdTorch(v3 p) {
    hit h = {1e9f, M_NONE};
    U(&h, sdRoundCone(p, V(0, -0.35f, 0), V(0, 0.05f, 0), 0.025f, 0.05f), M_WOOD);
    U(&h, sdCyl(sub(p, V(0, 0.02f, 0)), 0.05f, 0.065f), M_IRON);
    v3 f = sub(p, V(0, 0.16f, 0));
    float fl = sdRoundCone(f, V(0, -0.06f, 0), V(0.01f * sinf(gtime * 9.0f), 0.16f + 0.03f * sinf(gtime * 13.0f), 0), 0.07f, 0.005f);
    if (fl < 0.05f && !gShadow) fl -= 0.025f * vnoise(V(f.x * 20.0f, f.y * 12.0f - gtime * 8.0f, f.z * 20.0f));
    if (!gShadow) U(&h, fl * 0.8f, M_FLAME);
    return h;
}


// =====================================================================================
//                         CARTOON OBJECTS (biggest eaters)
// =====================================================================================
// 30 baby Hanuman. q: 0 arm reach(0 down..1 forward) 1 leg tuck 2 mouth 3 tail phase 4 eyes 5 head turn 6 belly-pat
static hit sdHanuman(v3 p, const float *q) {
    hit h = {1e9f, M_NONE};
    // tail: rises from lower back, sweeps up behind, curls at the tip
    {
        v3 prev = V(0, 0.22f, -0.1f); float best = 1e9f;
        for (int i = 1; i <= 16; i++) {
            float s = i / 16.0f;
            float th = -1.3f + s * 4.6f + 0.2f * sinf(q[3] + s * 3.0f);
            float r = 0.34f * (1.0f - 0.6f * s);
            v3 pt = V(0.04f * sinf(s * 4.0f + q[3]), 0.5f + r * sinf(th), -0.22f - r * cosf(th) - 0.1f * s);
            best = smin(best, sdCap(p, prev, pt, 0.034f - 0.012f * s), 0.015f);
            prev = pt;
        }
        U(&h, best, PM(P_HFUR));
    }
    // torso: child-like, upright, slightly pot-bellied
    U(&h, sdRoundCone(p, V(0, 0.3f, 0), V(0, 0.5f, 0), 0.135f, 0.12f), PM(P_HFUR));
    U(&h, sdEll(sub(p, V(0, 0.33f, 0.06f)), V(0.1f, 0.11f, 0.08f)), PM(P_HFACE));         // pale belly
    // sacred thread (janeu) diagonally across the chest
    { v3 j = rotZ(sub(p, V(0, 0.4f, 0)), 0.75f); U(&h, sdTorus(rotX(j, 1.5708f), 0.14f, 0.009f), PM(P_YELLOW)); }
    // dhoti + gold belt
    U(&h, sdRoundCone(p, V(0, 0.27f, 0), V(0, 0.17f, 0.0f), 0.138f, 0.145f), PM(P_RED));
    U(&h, sdTorus(sub(p, V(0, 0.28f, 0)), 0.138f, 0.018f), M_GOLD);
    U(&h, sdSph(sub(p, V(0, 0.28f, 0.15f)), 0.025f), M_GEM);
    // gold necklace with pendant
    U(&h, sdTorus(rotX(sub(p, V(0, 0.52f, 0.02f)), 0.25f), 0.095f, 0.016f), M_GOLD);
    U(&h, sdSph(sub(p, V(0, 0.47f, 0.115f)), 0.022f), M_GOLD);
    // legs
    for (int s = -1; s <= 1; s += 2) {
        v3 hip = V(0.075f * s, 0.18f, 0.0f);
        float tk = q[1];
        v3 knee = add(hip, V(0.03f * s, -0.12f + 0.1f * tk, 0.04f + 0.08f * tk));
        v3 foot = add(knee, V(0.0f, -0.11f + 0.06f * tk, -0.02f - 0.1f * tk));
        U(&h, fminf(sdCap(p, hip, knee, 0.05f), sdCap(p, knee, foot, 0.045f)), PM(P_HFUR));
        U(&h, sdEll(sub(p, add(foot, V(0, -0.015f, 0.03f))), V(0.045f, 0.028f, 0.065f)), PM(P_HFACE));
        U(&h, sdTorus(sub(p, add(foot, V(0, 0.03f, 0))), 0.045f, 0.01f), M_GOLD);   // anklet
    }
    // arms (q0 reach: 0 down .. 1 straight up)
    for (int s = -1; s <= 1; s += 2) {
        v3 S = V(0.15f * s, 0.49f, 0.0f);
        float a = (s > 0 && q[8] > 0.001f ? q[8] : q[0]) * 3.0f;
        v3 d = norm(V((0.22f + 0.35f * sstep(1.5f, 2.6f, a)) * s, -cosf(a), sinf(a)));
        v3 E = add(S, mul(d, 0.17f));
        v3 Hn = add(E, mul(d, 0.16f));
        U(&h, fminf(sdCap(p, S, E, 0.042f), sdCap(p, E, Hn, 0.038f)), PM(P_HFUR));
        U(&h, sdSph(sub(p, Hn), 0.048f), PM(P_HFACE));
        U(&h, sdSph(sub(p, S), 0.06f), PM(P_HFUR));
        v3 ar = sub(p, add(S, mul(d, 0.08f)));
        U(&h, sdCap(ar, mul(d, -0.014f), mul(d, 0.014f), 0.052f), M_GOLD);           // armlet
        v3 wr = sub(p, add(E, mul(d, 0.11f)));
        U(&h, sdCap(wr, mul(d, -0.01f), mul(d, 0.01f), 0.046f), M_GOLD);             // bracelet
    }
    // head
    v3 hp = sub(p, V(0, 0.75f, 0)); hp = rotY(hp, -q[5]); hp = rotX(hp, q[7]);
    if (len(hp) < 0.5f) {
        U(&h, sdSph(hp, 0.2f), PM(P_HFUR));
        // face mask: pale, heart-shaped
        U(&h, sdEll(sub(hp, V(0, 0.0f, 0.1f)), V(0.15f, 0.15f, 0.12f)), PM(P_HFACE));
        // the famous jaw (hanu): big puffed cheeks + jutting lower jaw
        for (int s = -1; s <= 1; s += 2) U(&h, sdSph(sub(hp, V(0.075f * s, -0.1f, 0.13f)), 0.085f), PM(P_HFACE));
        U(&h, sdEll(sub(hp, V(0, -0.15f, 0.16f)), V(0.1f, 0.07f, 0.09f)), PM(P_HFACE));
        float mo = q[2];
        if (mo > 0.02f) U(&h, sdEll(sub(hp, V(0, -0.135f, 0.235f)), V(0.045f, 0.008f + 0.04f * mo, 0.035f)), PM(P_DARK));
        else { v3 sm = sub(hp, V(0, -0.1f, 0.235f)); U(&h, fmaxf(fabsf(len2(sm.x, sm.y) - 0.04f) - 0.006f, fmaxf(sm.y + 0.015f, fabsf(sm.z - 0.0f) - 0.03f)), PM(P_DARK)); }
        // small nose
        U(&h, sdEll(sub(hp, V(0, -0.055f, 0.24f)), V(0.018f, 0.011f, 0.012f)), PM(P_DARK));
        // big expressive eyes: white sclera + dark iris + highlight
        float op = clampf(q[4], 0.08f, 1.0f);
        for (int s = -1; s <= 1; s += 2) {
            v3 e = sub(hp, V(0.065f * s, 0.035f, 0.19f));
            U(&h, sdEll(e, V(0.04f, 0.048f * op, 0.03f)), PM(P_WHITE));
            v3 ir = sub(e, V(0.004f * s, 0.008f + 0.018f * q[9], 0.024f - 0.006f * q[9]));
            U(&h, sdEll(ir, V(0.024f, 0.03f * op, 0.012f)), PM(P_DARK));
            if (op > 0.4f) U(&h, sdSph(sub(ir, V(0.008f, 0.012f, 0.01f)), 0.008f), PM(P_WHITE));
            { v3 bp = rotZ(sub(hp, V(0.07f * s, 0.105f, 0.19f)), 0.22f * s); U(&h, sdCap(bp, V(-0.03f, 0, 0), V(0.03f, 0, 0), 0.009f), PM(P_DARK)); }
            // rounded human-like ears at the sides
            v3 ea = sub(hp, V(0.2f * s, 0.0f, 0.0f));
            U(&h, sdEll(ea, V(0.03f, 0.055f, 0.05f)), PM(P_HFACE));
        }
        // red U-shaped tilak on the forehead
        { v3 t = sub(hp, V(0, 0.12f, 0.175f));
          float u = fmaxf(fabsf(len2(t.x, t.y + 0.03f) - 0.03f) - 0.006f, fabsf(t.z) - 0.02f); u = fmaxf(u, t.y - 0.01f);
          float l = sdCap(t, V(0, -0.015f, 0), V(0, 0.03f, 0), 0.006f);
          U(&h, fminf(u, l), PM(P_RED)); }
        // golden mukut (crown) with a gem
        { v3 cr = sub(hp, V(0, 0.15f, -0.01f));
          float dc = sdRoundCone(cr, V(0, 0, 0), V(0, 0.16f, 0), 0.15f, 0.04f);
          dc = fmaxf(dc, -cr.y);
          float aa = atan2f(cr.z, cr.x);
          dc -= 0.01f * fmaxf(0, sinf(aa * 8.0f)) * sstep(0.0f, 0.06f, cr.y);
          dc = fminf(dc, sdSph(sub(cr, V(0, 0.19f, 0)), 0.035f));
          U(&h, dc, M_GOLD);
          U(&h, sdSph(sub(cr, V(0, 0.05f, 0.145f)), 0.025f), M_GEM); }
        // earrings
        for (int s = -1; s <= 1; s += 2) U(&h, sdTorus(rotZ(sub(hp, V(0.205f * s, -0.07f, 0.0f)), 1.5708f), 0.025f, 0.007f), M_GOLD);
    }
    return h;
}

// 33 Bakunawa sea dragon. q: 0 rise 0..1, 1 head yaw, 2 head pitch, 3 jaw, 4 wiggle phase, 5 coil radius scale
static v3 bkPath(float s, const float *q) {
    float R = 1.4f * (q[5] > 0 ? q[5] : 1.0f) * (1.0f - 0.55f * s);
    float a = s * 5.0f + q[4] * 0.6f;
    return V(R * sinf(a), -3.0f + 7.5f * s * q[0], R * cosf(a) - 0.6f * s);
}
static hit sdBakunawa(v3 p, const float *q) {
    hit h = {1e9f, M_NONE};
    const int N = 22; float bd = 1e9f, bel = 1e9f, fin = 1e9f;
    v3 prev = bkPath(0, q);
    for (int i = 1; i <= N; i++) {
        float s = (float)i / N; v3 cur = bkPath(s, q);
        float r = 0.42f - 0.14f * s;
        v3 m = mul(add(prev, cur), 0.5f);
        if (len(sub(p, m)) < len(sub(cur, prev)) * 0.5f + 1.6f) {
            bd = smin(bd, sdCap(p, prev, cur, r), 0.08f);
            v3 tg = norm(sub(cur, prev)); v3 side = norm(cross(tg, V(0, 1, 0))); v3 up = cross(side, tg);
            bel = fminf(bel, sdCap(p, add(prev, mul(up, -r * 0.45f)), add(cur, mul(up, -r * 0.45f)), r * 0.7f));
            v3 fc = add(m, mul(up, r * 0.95f)); v3 fl = sub(p, fc);
            float fd = fmaxf(sdSph(fl, r * 0.55f), fabsf(dot(fl, side)) - 0.025f);
            fin = fminf(fin, fmaxf(fd, -dot(fl, up)));
        }
        prev = cur;
    }
    U(&h, bd, PM(P_DRAGON)); U(&h, fin, PM(P_FIN));
    v3 hc = bkPath(1.0f, q); v3 tg = norm(sub(hc, bkPath(0.95f, q)));
    float yaw = atan2f(tg.x, tg.z) + q[1], pit = -asinf(clampf(tg.y, -1, 1)) * 0.6f + q[2];
    v3 hp = rotX(rotY(sub(p, hc), -yaw), pit);
    if (len(hp) < 2.2f) {
        float jaw = q[3];
        float upper = sdRoundCone(hp, V(0, 0.08f, 0.0f), V(0, 0.12f, 0.95f), 0.36f, 0.17f);
        upper = fmaxf(upper, -(hp.y - 0.02f));
        v3 lp = rotX(hp, -jaw * 0.7f);
        float lower = sdRoundCone(lp, V(0, 0.0f, 0.0f), V(0, -0.05f, 0.85f), 0.3f, 0.13f);
        lower = fmaxf(lower, lp.y - 0.02f);
        U(&h, fminf(upper, lower), PM(P_DRAGON));
        U(&h, fmaxf(sdRoundCone(hp, V(0, 0.0f, 0.05f), V(0, 0.0f, 0.85f), 0.3f, 0.12f), fmaxf(-(hp.y - 0.04f), lp.y + 0.02f)), PM(P_MOUTHR));
        for (int s = -1; s <= 1; s += 2) {
            U(&h, sdRoundCone(hp, V(0.18f * s, 0.32f, -0.05f), V(0.32f * s, 0.75f, -0.45f), 0.07f, 0.015f), PM(P_DRAGONB));
            v3 e = sub(hp, V(0.22f * s, 0.27f, 0.32f));
            U(&h, sdEll(e, V(0.08f, 0.06f, 0.06f)), PM(P_EYEGLOW));
            U(&h, sdEll(sub(e, V(0.02f * s, 0, 0.05f)), V(0.02f, 0.05f, 0.02f)), PM(P_DARK));
            v3 wg = sub(hp, V(0.38f * s, 0.05f, -0.35f)); wg = rotZ(wg, -0.6f * s);
            U(&h, fmaxf(sdEll(wg, V(0.55f, 0.08f, 0.38f)), -wg.y - 0.06f), PM(P_FIN));
            for (int k = 0; k < 4; k++) U(&h, sdRoundCone(hp, V(0.15f * s * (1.0f - k * 0.18f), 0.04f, 0.28f + k * 0.17f), V(0.15f * s * (1.0f - k * 0.18f), -0.07f, 0.28f + k * 0.17f), 0.025f, 0.004f), PM(P_WHITE));
        }
    }
    return h;
}
// 34 glowing moon (radius 1)
static hit sdMoon(v3 p) { hit h = {1e9f, M_NONE}; U(&h, len(p) - 1.0f, PM(P_MOON)); return h; }
// 35 Shesha: coiled serpent bed + 5 hooded heads. q0 hood spread
static hit sdShesha(v3 p, const float *q) {
    hit h = {1e9f, M_NONE};
    float bed = 1e9f;
    for (int k = 0; k < 3; k++) bed = smin(bed, sdTorus(sub(p, V(0, 0.18f + k * 0.26f, 0)), 1.25f - k * 0.12f, 0.17f), 0.05f);
    bed = fmaxf(bed, -p.y);
    U(&h, bed, PM(P_SHESHA));
    v3 a = V(1.1f, 0.6f, 0), b = V(1.45f, 1.6f, 0), c2 = V(1.25f, 2.4f, 0);
    float nk = smin(sdCap(p, a, b, 0.17f), sdCap(p, b, c2, 0.15f), 0.05f);
    U(&h, nk, PM(P_SHESHA));
    U(&h, fmaxf(nk - 0.01f, -(p.x - 1.3f)), PM(P_SHESHAB));
    float sp = 0.45f + 0.3f * q[0];
    for (int i = -2; i <= 2; i++) {
        float ang = i * sp * 0.5f;
        v3 hcn = add(c2, V(0.62f * sinf(ang) - 0.15f, 0.3f + 0.18f * cosf(ang), 0.05f));
        v3 hp = rotZ(sub(p, hcn), ang * 0.9f);
        float hd = sdEll(hp, V(0.22f, 0.36f, 0.08f));
        U(&h, smin(hd, sdCap(p, c2, hcn, 0.08f), 0.05f), PM(P_HOOD));
        U(&h, sdEll(sub(hp, V(0, -0.02f, 0.05f)), V(0.13f, 0.26f, 0.05f)), PM(P_SHESHAB));
        U(&h, sdEll(sub(hp, V(0, 0.33f, 0.07f)), V(0.09f, 0.08f, 0.12f)), PM(P_HOOD));
        for (int s = -1; s <= 1; s += 2) U(&h, sdSph(sub(hp, V(0.045f * s, 0.36f, 0.18f)), 0.022f), PM(P_EYEGLOW));
    }
    return h;
}
// 36 bundle: prm 0 = baby god (white cloth), prm 1 = rock wrapped in a blue blanket
static hit sdBundle2(v3 p, float kind) {
    hit h = {1e9f, M_NONE};
    if (kind < 0.5f) {
        U(&h, sdEll(p, V(0.16f, 0.26f, 0.16f)), PM(P_CLOTHW));
        U(&h, sdSph(sub(p, V(0, 0.2f, 0.06f)), 0.1f), PM(P_HFACE));
        for (int s = -1; s <= 1; s += 2) U(&h, sdSph(sub(p, V(0.035f * s, 0.22f, 0.15f)), 0.015f), PM(P_DARK));
    } else {
        U(&h, sdEll(p, V(0.17f, 0.27f, 0.17f)), PM(P_BLANKETB));
        U(&h, sdSph(sub(p, V(0, 0.2f, 0.06f)), 0.11f) + 0.01f * vnoise(mul(p, 30.0f)), PM(P_ROCKG));
    }
    return h;
}

// 37 props. prm: 0 bathtub, 1 thatched shelter, 2 mistletoe dart, 3 spear, 4 sea foam, 5 stone pillar (q0 = crack/burst 0..1)
// cartoon skull, origin at the bottom of the head
// cow head: g mouth/chew phase, crown, party hat, eyelids 0..1.3, gaze, grass in the mouth
static int cowPatch(v3 p) { return sinf(p.x * 6.1f + 1.3f) + sinf(p.y * 5.3f + 2.1f * p.z) + sinf(p.z * 5.7f - 0.6f + 1.7f * p.x) > 0.75f ? PM(P_DARK) : PM(P_WHITE); }
static void sdCowHead(v3 l, float chew, float crown, float hat, float ow, float gx, float gy, float grass, hit *h) {
    v3 m = V(fabsf(l.x), l.y, l.z); float jx = 0.045f * sinf(chew), jy = 0.03f * (0.5f + 0.5f * cosf(chew));
    float sk = smin(sdEll(l, V(0.19f, 0.22f, 0.19f)), sdEll(sub(l, V(0, -0.10f, 0.12f)), V(0.15f, 0.15f, 0.17f)), 0.05f);
    U(h, sk, l.x > 0.035f && l.y > -0.09f ? PM(P_BARK) : PM(P_WHITE));
    U(h, smin(sdEll(sub(l, V(0, -0.155f, 0.24f)), V(0.175f, 0.105f, 0.12f)), sdEll(sub(l, V(jx, -0.235f - jy, 0.20f)), V(0.13f, 0.06f, 0.10f)), 0.02f), PM(P_PINK));
    U(h, sdEll(rotZ(sub(m, V(0.070f, -0.135f, 0.350f)), 0.5f), V(0.013f, 0.026f, 0.014f)), PM(P_DARK));
    U(h, sdCap(l, V(-0.10f + jx, -0.215f - 0.5f * jy, 0.312f), V(0.10f + jx, -0.215f - 0.5f * jy, 0.312f), 0.011f), PM(P_MOUTHR));
    for (int s = -1; s <= 1; s += 2) { v3 w = sub(l, V(0.095f * s, 0.075f, 0.155f));
        if (ow > 0.25f) { float ew = sdEll(w, V(0.078f, 0.095f * ow, 0.06f)); U(h, ew, PM(P_CLOTHW)); U(h, fmaxf(len2(w.x - 0.028f * gx + 0.012f * s, w.y - 0.035f * gy) - 0.042f, fabsf(ew) - 0.006f), PM(P_DARK)); if (ow < 0.95f) U(h, fmaxf(sdEll(w, V(0.085f, 0.102f, 0.066f)), -(w.y - 0.095f * (2 * ow - 1.0f))), s > 0 ? PM(P_BARK) : PM(P_SAND)); }
        else U(h, sdCap(w, V(-0.065f, 0, 0.045f), V(0.065f, 0, 0.045f), 0.014f), PM(P_DARK)); }
    v3 er = rotZ(sub(m, V(0.27f, 0.10f, -0.02f)), 0.35f + 0.10f * sinf(gtime * 3.0f)); U(h, sdEll(er, V(0.125f, 0.06f, 0.035f)), PM(P_BARK)); U(h, sdEll(sub(er, V(0.01f, -0.005f, 0.022f)), V(0.085f, 0.035f, 0.02f)), PM(P_PINK));
    U(h, tube(m, V(0.12f, 0.17f, 0), V(0.25f, 0.21f, 0), V(0.23f, 0.35f, 0.02f), 0.045f, 0.036f, 0.010f), PM(P_SAND));
    if (crown > 0.05f) { hit ch = {1e9f, M_NONE}; float g = 0.66f * crown; sdCrownFl(mul(sub(l, V(0, 0.17f, 0.0f)), 1.0f / g), &ch); U(h, ch.d * g, ch.m); }
    if (hat > 0.05f) { v3 k = sub(l, V(0, 0.20f, 0.0f)); U(h, sdRoundCone(k, V(0, 0, 0), V(0, 0.28f, 0), 0.12f, 0.012f) * 0.9f, fmodf(k.y * 11.0f + k.x * 4.0f + 20.0f, 2.0f) < 1 ? PM(P_TEAL) : PM(P_ORANGE)); U(h, sdSph(sub(k, V(0, 0.31f, 0)), 0.045f), PM(P_WHITE)); }
    if (grass > 0.05f) for (int i = 0; i < 5; i++) { float x = (i - 2) * 0.04f; U(h, tube(l, V(x + jx, -0.21f, 0.28f), V(x * 1.8f + jx, -0.20f, 0.40f), V(x * 3.4f + jx * 2, -0.30f - 0.03f * (i & 1), 0.40f), 0.015f, 0.013f, 0.004f), PM(P_GREEN)); }
}
// crenellated wall top along x: stepped merlons
static float merlons(v3 p, float hw, float th, float w) { float c = clampf(roundf(p.x / (2 * w)), -floorf(hw / (2 * w)), floorf(hw / (2 * w))); v3 q = V(p.x - c * 2 * w, p.y, p.z); return fminf(sdBox(sub(q, V(0, 0.35f * w, 0)), V(0.72f * w, 0.35f * w, th), 0.01f), sdBox(sub(q, V(0, 0.95f * w, 0)), V(0.38f * w, 0.35f * w, th), 0.01f)); }
static void sdSkull(v3 l, hit *h) {
    float d = smin(sdSph(sub(l, V(0, 0.27f, 0)), 0.24f), sdBox(sub(l, V(0, 0.07f, 0.07f)), V(0.10f, 0.05f, 0.08f), 0.03f), 0.06f);
    v3 m = V(fabsf(l.x), l.y, l.z);
    float eye = sdSph(sub(m, V(0.095f, 0.26f, 0.21f)), 0.078f), no = sdEll(sub(l, V(0, 0.16f, 0.24f)), V(0.03f, 0.04f, 0.06f));
    U(h, fmaxf(fmaxf(d, -eye), -no), PM(P_WHITE));
    U(h, fmaxf(eye, sdSph(sub(l, V(0, 0.27f, 0)), 0.215f)), PM(P_DARK)); U(h, sdSph(sub(l, V(0, 0.17f, 0.15f)), 0.05f), PM(P_DARK));
    for (int i = -1; i <= 1; i++) U(h, sdCap(l, V(0.055f * i, 0.03f, 0.185f), V(0.055f * i, 0.09f, 0.185f), 0.008f), PM(P_DARK));
}
static hit sdProp37(v3 p, float kind, const float *q) {
    hit h = {1e9f, M_NONE};
    int k = (int)(kind + 0.5f);
    if (k == 0) { // cartoon bathtub (white enamel, gold feet, water)
        float outer = sdBox(sub(p, V(0, 0.38f, 0)), V(0.75f, 0.25f, 0.36f), 0.16f);
        float inner = sdBox(sub(p, V(0, 0.55f, 0)), V(0.66f, 0.3f, 0.27f), 0.12f);
        U(&h, fmaxf(outer, -inner), PM(P_WHITE));
        U(&h, fmaxf(inner, p.y - 0.5f), PM(P_SKYBLUE));
        for (int a = -1; a <= 1; a += 2) for (int b = -1; b <= 1; b += 2) U(&h, sdSph(sub(p, V(0.6f * a, 0.07f, 0.24f * b)), 0.08f), M_GOLD);
    } else if (k == 1) { // thatched shelter: 4 poles + pitched straw roof
        float poles = 1e9f;
        for (int a = -1; a <= 1; a += 2) for (int b = -1; b <= 1; b += 2) poles = fminf(poles, sdCap(p, V(1.1f * a, 0, 0.8f * b), V(1.1f * a, 2.9f, 0.8f * b), 0.06f));
        U(&h, poles, PM(P_TRUNK));
        v3 r = sub(p, V(0, 2.9f, 0));
        float roof = fmaxf(fabsf(r.z) * 0.9f + r.y - 0.75f, fmaxf(-r.y, fabsf(r.x) - 1.35f));
        if (!gShadow) roof -= 0.02f * vnoise(V(p.x * 3.0f, p.y * 25.0f, p.z * 3.0f));
        U(&h, roof * 0.7f, PM(P_THATCH));
    } else if (k == 2) { // mistletoe dart: stick + leaves + white berries (points along +z)
        U(&h, sdCap(p, V(0, 0, -0.5f), V(0, 0, 0.5f), 0.025f), PM(P_TRUNK));
        U(&h, sdRoundCone(p, V(0, 0, 0.45f), V(0, 0, 0.62f), 0.04f, 0.005f), PM(P_TRUNK));
        for (int i = 0; i < 4; i++) {
            float a = i * 1.57f + 0.5f; v3 l = sub(p, V(0.09f * cosf(a), 0.09f * sinf(a), -0.35f + 0.08f * (i % 2)));
            l = rotZ(l, -a); U(&h, sdEll(l, V(0.1f, 0.03f, 0.05f)), PM(P_GRASS));
        }
        for (int i = 0; i < 3; i++) U(&h, sdSph(sub(p, V(0.04f * (i - 1), 0.05f, -0.3f)), 0.035f), PM(P_WHITE));
    } else if (k == 3) { // spear along +z
        U(&h, sdCap(p, V(0, 0, -1.3f), V(0, 0, 0.9f), 0.03f), PM(P_TRUNK));
        v3 t = sub(p, V(0, 0, 1.05f));
        float tip = fmaxf(sdEll(t, V(0.07f, 0.02f, 0.22f)), 0.0f - 1.0f);
        U(&h, tip, M_STEEL);
    } else if (k == 4) { // sea foam: lumpy white blob
        float d = 1e9f;
        for (int i = 0; i < 7; i++) { float r1 = hash3(i, 3, 1), r2 = hash3(i, 5, 2), r3 = hash3(i, 7, 3);
            d = smin(d, sdSph(sub(p, V((r1 - 0.5f) * 0.7f, (r2 - 0.3f) * 0.3f, (r3 - 0.5f) * 0.7f)), 0.18f + 0.12f * r2), 0.08f); }
        U(&h, d, PM(P_CLOUD));
    } else if (k == 6) { // giant world tree with one long branch toward +x (Odin hangs at x=2.2, y=3.1)
        float tr = sdRoundCone(p, V(0, 0, 0), V(0, 3.6f, 0), 0.7f, 0.42f);
        if (!gShadow) tr -= 0.06f * vnoise(V(p.x * 3.0f, p.y * 1.2f, p.z * 3.0f));
        tr = smin(tr, sdCap(p, V(0, 3.2f, 0), V(2.4f, 3.7f, 0.1f), 0.16f), 0.2f);
        tr = smin(tr, sdCap(p, V(0, 3.4f, 0), V(-1.8f, 4.6f, -0.4f), 0.18f), 0.2f);
        tr = smin(tr, sdCap(p, V(0, 3.6f, 0), V(0.4f, 5.4f, -0.6f), 0.2f), 0.2f);
        for (int r = 0; r < 5; r++) { float a = r * 1.26f; tr = smin(tr, sdCap(p, V(0, 0.15f, 0), V(1.2f * cosf(a), -0.05f, 1.2f * sinf(a)), 0.16f), 0.2f); }
        U(&h, tr, PM(P_TRUNK));
        U(&h, sdCap(p, V(2.2f, 3.62f, 0.05f), V(2.2f, 3.15f, 0.05f), 0.02f), PM(P_THATCH)); // rope
        float crown = 1e9f;
        for (int i = 0; i < 9; i++) { float a = i * 0.7f; v3 c = V(1.6f * cosf(a) * (0.6f + 0.4f * hash3(i, 1, 1)), 5.1f + 0.7f * hash3(i, 2, 2), -0.4f + 1.2f * sinf(a) * 0.6f);
            crown = smin(crown, sdSph(sub(p, c), 0.85f + 0.3f * hash3(i, 3, 3)), 0.3f); }
        U(&h, crown, PM(P_CYPRESS));
        U(&h, fmaxf(crown - 0.06f, -(p.y - 5.4f)), PM(P_CLOUD)); // snow on top
    } else if (k == 7) { // ring of glowing runes around +y axis (q0 = reveal 0..1)
        float rv = q[0]; float best = 1e9f;
        for (int i = 0; i < 9; i++) {
            if (i > rv * 9.0f) break;
            float a = i * 0.698f + gtime * 0.4f; v3 c = sub(p, V(1.0f * cosf(a), 1.3f + 0.15f * sinf(i * 1.7f), 1.0f * sinf(a)));
            c = rotY(c, -a);
            float g = sdBox(sub(c, V(0, 0, 0)), V(0.012f, 0.16f, 0.012f), 0.0f);
            g = fminf(g, sdBox(sub(rotZ(c, 0.6f * ((i % 3) - 1)), V(0.06f, 0.06f, 0)), V(0.07f, 0.012f, 0.012f), 0.0f));
            g = fminf(g, sdBox(sub(rotZ(c, -0.7f), V(0.05f, -0.06f, 0)), V(0.06f, 0.012f, 0.012f), 0.0f));
            best = fminf(best, g);
        }
        U(&h, best, PM(P_EYEGLOW));
    } else if (k == 8) { // clay oil lamp with a flame
        U(&h, sdEll(sub(p, V(0, 0.05f, 0)), V(0.12f, 0.05f, 0.08f)), PM(P_ROCKB));
        U(&h, sdRoundCone(p, V(0.1f, 0.06f, 0), V(0.16f, 0.07f, 0), 0.03f, 0.015f), PM(P_ROCKB));
        float fl = 0.012f * sinf(gtime * 17.0f);
        U(&h, sdRoundCone(sub(p, V(0.16f + fl, 0, 0)), V(0, 0.08f, 0), V(0, 0.19f, 0), 0.03f, 0.004f), PM(P_SUN));
    } else if (k == 9) { // three-storey stone house; lit top window at (0.9, 2.6, 0.5)
        float b = sdBox(sub(p, V(0, 1.6f, 0)), V(1.4f, 1.6f, 0.5f), 0.02f);
        float w = sdBox(sub(p, V(0.9f, 2.6f, 0.5f)), V(0.3f, 0.35f, 0.25f), 0.0f);
        float w2 = sdBox(sub(p, V(-0.6f, 1.5f, 0.5f)), V(0.22f, 0.3f, 0.2f), 0.0f);
        U(&h, fmaxf(fmaxf(b, -w), -w2), PM(P_ROCKL));
        U(&h, fmaxf(w, -(p.z - 0.32f)), PM(P_WINDOW)); U(&h, fmaxf(w2, -(p.z - 0.32f)), PM(P_WINDOW));
        U(&h, sdBox(sub(p, V(0.9f, 2.23f, 0.58f)), V(0.36f, 0.04f, 0.12f), 0.01f), PM(P_MARBLE)); // sill
        v3 r = sub(p, V(0, 3.2f, 0)); U(&h, fmaxf(fabsf(r.z) * 1.2f + r.y - 0.55f, fmaxf(-r.y, fabsf(r.x) - 1.5f)) * 0.7f, PM(P_ROCKB));
        for (int i = 0; i < 3; i++) U(&h, sdBox(sub(p, V(0, 1.07f * i + 0.02f, 0.52f)), V(1.42f, 0.03f, 0.03f), 0.0f), PM(P_ROCKB));
    } else if (k == 10) { // glowing pot of sacred water on a little stand
        U(&h, sdCyl(sub(p, V(0, 0.25f, 0)), 0.25f, 0.06f), PM(P_TRUNK));
        U(&h, sdCyl(sub(p, V(0, 0.52f, 0)), 0.03f, 0.25f), PM(P_TRUNK));
        float pot = fmaxf(sdEll(sub(p, V(0, 0.75f, 0)), V(0.22f, 0.2f, 0.22f)), p.y - 0.9f);
        U(&h, pot, M_GOLD);
        U(&h, sdCyl(sub(p, V(0, 0.88f, 0)), 0.012f, 0.15f), PM(P_EYEGLOW));
    } else if (k == 11) { // golden halo ring (q0 size)
        float s = 0.3f + 0.5f * q[0];
        U(&h, sdTorus(rotX(p, 1.5708f), s, 0.025f), PM(P_EYEGLOW));
    } else if (k == 12) { // dark curse swirl
        float best = 1e9f;
        for (int i = 0; i < 3; i++) { v3 c = rotY(p, gtime * 2.0f + i * 2.1f);
            float r = len2(c.x, c.z); float a = atan2f(c.z, c.x);
            float sp = fabsf(r - (0.25f + 0.1f * a + 0.2f * i)) - 0.05f;
            best = fminf(best, fmaxf(sp, fabsf(c.y - 0.2f * i - 0.1f * sinf(a * 2.0f)) - 0.06f)); }
        U(&h, fmaxf(best, len(p) - 1.0f), PM(P_PURPLE));
    } else if (k == 13) { // desert bush (q0 = shake)
        v3 b = sub(p, V(0.05f * q[0] * sinf(gtime * 40.0f), 0, 0)); float bush = 1e9f;
        for (int i = 0; i < 7; i++) { float a = i * 0.9f; bush = smin(bush, sdSph(sub(b, V(0.42f * cosf(a) * (i > 0), 0.45f + 0.18f * (i == 0) + 0.08f * sinf(a * 3.0f), 0.38f * sinf(a) * (i > 0))), 0.38f - 0.05f * (i > 0)), 0.12f); }
        bush += 0.03f * (vnoise(mul(b, 9.0f)) - 0.5f);
        U(&h, bush, PM(P_LEAF));
        U(&h, sdCap(b, V(0, 0, 0), V(0, 0.3f, 0), 0.06f), PM(P_TRUNK));
    } else if (k == 14) { // pillar of fire from the sky (q0 = strength)
        float st = q[0]; if (st > 0.01f) {
            float r = (0.15f + 0.55f * st) * (1.0f + 0.12f * sinf(p.y * 3.0f - gtime * 30.0f));
            float beam = fmaxf(len2(p.x, p.z) - r, fmaxf(-p.y, p.y - 14.0f));
            U(&h, beam, M_FLAME);
            U(&h, fmaxf(len2(p.x, p.z) - r * 0.45f, fmaxf(-p.y, p.y - 14.0f)), PM(P_EYEGLOW)); }
    } else if (k == 15) { // rock cliff with a waterfall falling at the front (x in [-0.7,0.7])
        float rock = sdBox(sub(p, V(0, 2.2f, -1.5f)), V(2.6f, 2.4f, 0.6f), 0.3f) + 0.15f * (vnoise(mul(p, 1.6f)) - 0.5f);
        rock = fmaxf(rock, -sdBox(sub(p, V(0, 2.2f, -0.4f)), V(0.85f, 2.6f, 0.9f), 0.0f));
        U(&h, rock, PM(P_ROCKG));
        float sheet = sdBox(sub(p, V(0, 2.2f, -0.9f)), V(0.8f, 2.35f, 0.08f), 0.06f);
        float streak = 0.5f + 0.5f * sinf(p.y * 9.0f + gtime * 28.0f + 5.0f * sinf(p.x * 7.0f));
        U(&h, sheet, streak > 0.75f ? PM(P_WHITE) : PM(P_SKYBLUE));
        for (int i = 0; i < 5; i++) U(&h, sdSph(sub(p, V(-0.6f + 0.3f * i, -0.05f + 0.06f * sinf(gtime * 9.0f + i), 0.1f + 0.15f * (i & 1))), 0.26f), PM(P_WHITE));
    } else if (k == 16) { // salmon with Loki's little horns, facing +x (q0 = wiggle)
        float w = 0.35f * sinf(gtime * 14.0f) * (0.4f + q[0]);
        v3 f = p; f.z -= w * fmaxf(0.0f, -f.x) * 0.6f;
        float body = sdEll(f, V(0.45f, 0.17f, 0.11f));
        float tail = sdBox(rotY(sub(f, V(-0.52f, 0, 0)), 0.0f), V(0.1f, 0.15f, 0.02f), 0.02f);
        float fin = sdBox(sub(f, V(0.0f, 0.17f, 0)), V(0.12f, 0.06f, 0.015f), 0.02f);
        U(&h, smin(smin(body, tail, 0.05f), fin, 0.03f), f.y > -0.04f ? PM(P_PINK) : PM(P_WHITE));
        U(&h, sdBox(sub(f, V(0.05f, -0.0f, 0)), V(0.3f, 0.025f, 0.115f), 0.0f) + 0.002f, PM(P_ORANGE));
        for (int s = -1; s <= 1; s += 2) {
            U(&h, sdSph(sub(f, V(0.3f, 0.05f, 0.09f * s)), 0.035f), PM(P_WHITE));
            U(&h, sdSph(sub(f, V(0.32f, 0.05f, 0.11f * s)), 0.018f), PM(P_BLACK));
            U(&h, sdRoundCone(sub(f, V(0.22f, 0.12f, 0.06f * s)), V(0, 0, 0), V(-0.04f, 0.16f, 0.05f * s), 0.03f, 0.008f), M_GOLD); }
        U(&h, sdTorus(sub(f, V(0.22f, 0.13f, 0)), 0.07f, 0.02f), PM(P_GREEN));
    } else if (k == 17) { // lotus: stem from the bed, pads at the water line y=0, flower on top (q0 = open)
        float op = q[0];
        U(&h, sdCap(p, V(0, -1.2f, 0), V(0.03f * sinf(gtime), 0.35f, 0), 0.07f), PM(P_GREEN));
        for (int i = 0; i < 3; i++) { v3 c = sub(p, V(0.6f * cosf(i * 2.3f + 0.4f), 0.0f, 0.6f * sinf(i * 2.3f + 0.4f)));
            U(&h, fmaxf(sdCyl(c, 0.012f, 0.42f - 0.06f * i), -sdBox(rotY(c, i * 1.3f), V(0.4f, 0.1f, 0.03f), 0.0f) - 0.0f), PM(P_LEAF)); }
        v3 f = sub(p, V(0, 0.42f, 0));
        for (int i = 0; i < 8; i++) { float a = i * 0.785f; v3 r = rotY(f, a); float t = 0.35f + 0.55f * op + 0.2f * (i & 1);
            v3 rr = rotX(sub(r, V(0, 0, 0.12f)), -t);
            U(&h, sdEll(sub(rr, V(0, 0.2f, 0)), V(0.09f, 0.22f, 0.04f)), PM(P_PINK)); }
        U(&h, sdCyl(sub(f, V(0, 0.05f, 0)), 0.05f, 0.09f), PM(P_YELLOW));
    } else if (k == 19) { // nest with a parakeet; q0 nest grows, q1 bird pops in, q2 head turn, q3 wing flap
        float g = fmaxf(q[0], 0.02f), b = q[1]; v3 n = mul(p, 1.0f / g); hit nh = {1e9f, M_NONE};
        float tw = 0.02f * sinf(atan2f(n.z, n.x) * 9.0f + n.y * 40.0f);
        U(&nh, smin(sdTorus(sub(n, V(0, 0.10f, 0)), 0.2f, 0.065f), sdEll(sub(n, V(0, 0.04f, 0)), V(0.2f, 0.06f, 0.2f)), 0.05f) - tw, PM(P_THATCH));
        U(&h, nh.d * g * 0.8f, nh.m);
        if (b > 0.05f) { v3 l = mul(rotY(sub(p, V(0, 0.16f, 0)), -q[2]), 1.0f / b); hit w = {1e9f, M_NONE};
            U(&w, sdEll(sub(l, V(0, 0.13f, -0.02f)), V(0.13f, 0.15f, 0.16f)), PM(P_GREEN));
            U(&w, sdSph(sub(l, V(0, 0.33f, 0.05f)), 0.115f), PM(P_GREEN));
            U(&w, sdTorus(sub(l, V(0, 0.245f, 0.03f)), 0.085f, 0.022f), PM(P_PINK));
            U(&w, sdRoundCone(l, V(0, 0.335f, 0.15f), V(0, 0.27f, 0.2f), 0.045f, 0.012f), PM(P_RED));
            U(&w, sdRoundCone(l, V(0, 0.1f, -0.14f), V(0, 0.06f, -0.42f), 0.05f, 0.02f), PM(P_LEAF));
            for (int i = -1; i <= 1; i += 2) { v3 e = sub(l, V(0.07f * i, 0.365f, 0.125f)); U(&w, sdSph(e, 0.042f), PM(P_WHITE)); U(&w, sdSph(sub(e, V(0.008f * i, 0, 0.026f)), 0.024f), PM(P_DARK));
                U(&w, sdRoundCone(l, V(0.12f * i, 0.17f, 0), V((0.15f + 0.22f * q[3]) * i, 0.1f + 0.2f * q[3], -0.14f), 0.06f, 0.025f), PM(P_LEAF)); }
            U(&h, w.d * b * 0.9f, w.m); }
    } else if (k == 20) { // rocket flame: hangs down from the origin, q0 length
        float a = 1e9f, b = 1e9f, sc = fmodf(gtime * 3.2f, 1.0f);
        for (int i = 0; i < 6; i++) { float f = (i + sc) / 6.0f, w = 0.25f * (1 - f * 0.92f) * (0.8f + 0.5f * sstep(0, 0.2f, f));
            v3 c = V(0.13f * f * sinf(f * 7.0f - gtime * 26.0f), -f * q[0], 0.08f * f * cosf(f * 6.0f - gtime * 21.0f));
            a = smin(a, sdEll(sub(p, c), V(w, w * 1.8f, w)), 0.16f); if (f < 0.6f) b = smin(b, sdEll(sub(p, add(c, V(0, 0.03f, 0.17f * sqrtf(1 - f)))), V(w * 0.55f, w * 1.5f, w * 0.5f)), 0.05f); }
        U(&h, a * 0.8f, PM(P_ORANGE)); U(&h, b * 0.8f, PM(P_YELLOW));
    } else if (k == 21) { // small golden gate of heaven on its own cloud
        for (int i = -1; i <= 1; i += 2) { U(&h, sdCyl(sub(p, V(0.6f * i, 0.9f, 0)), 0.8f, 0.13f), M_GOLD); U(&h, sdSph(sub(p, V(0.6f * i, 1.85f, 0)), 0.17f), M_GOLD); }
        v3 a = sub(p, V(0, 1.55f, 0)); U(&h, fmaxf(fmaxf(fabsf(len2(a.x, a.y) - 0.6f) - 0.1f, fabsf(a.z) - 0.1f), -a.y), M_GOLD);
        for (int i = -2; i <= 2; i++) U(&h, sdCap(p, V(0.2f * i, 0.2f, 0), V(0.2f * i, 1.6f, 0), 0.03f), M_GOLD);
        float c = 1e9f; for (int i = 0; i < 6; i++) c = smin(c, sdSph(sub(p, V(-1.0f + 0.4f * i, -0.05f + 0.1f * (i & 1), 0.1f * sinf(i * 2.0f))), 0.34f), 0.12f);
        U(&h, c, PM(P_CLOUD));
    } else if (k == 22) { // rocky pinnacle, flat grassy top at y = 0
        float r = 0.8f - p.y * 0.28f; float a = atan2f(p.z, p.x);
        U(&h, fmaxf(len2(p.x, p.z) - r + 0.08f * sinf(a * 5.0f + p.y * 1.7f), p.y + 0.06f) * 0.75f, PM(P_ROCKB));
        U(&h, sdEll(sub(p, V(0, -0.06f, 0)), V(0.92f, 0.07f, 0.92f)), PM(P_GRASS));
    } else if (k == 23) { // monkey sitting; q0 wears a crown, q1 head turn, q2 right arm up, q3 mouth, q4 left arm up
        float fur = smin(sdEll(sub(p, V(0, 0.27f, 0)), V(0.19f, 0.25f, 0.17f)), sdSph(sub(p, V(0, 0.5f, 0.02f)), 0.12f), 0.08f);
        for (int s = -1; s <= 1; s += 2) { float up = s < 0 ? q[2] : q[4];
            v3 S = V(0.14f * s, 0.42f, 0.04f), H = V((0.24f + 0.04f * up) * s, 0.12f + 0.78f * up, 0.2f - 0.08f * up), E = V((0.27f + 0.06f * up) * s, 0.26f + 0.30f * up, 0.10f);
            fur = smin(fur, fminf(sdCap(p, S, E, 0.05f), sdCap(p, E, H, 0.043f)), 0.03f); U(&h, sdSph(sub(p, H), 0.058f), PM(P_SAND));
            fur = smin(fur, sdCap(p, V(0.12f * s, 0.12f, 0.02f), V(0.22f * s, 0.16f, 0.2f), 0.075f), 0.03f); U(&h, sdEll(sub(p, V(0.22f * s, 0.05f, 0.24f)), V(0.06f, 0.045f, 0.1f)), PM(P_SAND)); }
        fur = smin(fur, tube(p, V(0, 0.08f, -0.14f), V(0.35f, 0.0f, -0.4f), V(0.42f, 0.55f + 0.05f * sinf(gtime * 5.0f), -0.28f), 0.04f, 0.035f, 0.045f), 0.03f);
        v3 l = rotY(sub(p, V(0, 0.72f, 0.03f)), -q[1]); v3 m = V(fabsf(l.x), l.y, l.z);
        fur = fminf(fur, sdSph(l, 0.21f)); U(&h, fur, PM(P_BARK));
        U(&h, sdSph(sub(m, V(0.21f, 0.0f, 0)), 0.075f), PM(P_SAND));
        U(&h, smin(sdEll(sub(m, V(0.07f, 0.04f, 0.125f)), V(0.085f, 0.095f, 0.09f)), sdEll(sub(l, V(0, -0.07f, 0.15f)), V(0.12f, 0.085f, 0.09f)), 0.03f), PM(P_SAND));
        U(&h, sdSph(sub(m, V(0.07f, 0.055f, 0.19f)), 0.04f), PM(P_WHITE)); U(&h, sdSph(sub(m, V(0.066f, 0.055f, 0.222f)), 0.02f), PM(P_DARK));
        U(&h, sdEll(sub(l, V(0, -0.085f, 0.232f)), V(0.055f, 0.008f + 0.035f * q[3], 0.02f)), PM(P_DARK));
        if (q[0] > 0.5f) { hit ch = {1e9f, M_NONE}; sdCrownFl(mul(sub(l, V(0, 0.12f, -0.01f)), 1.0f / 0.72f), &ch); U(&h, ch.d * 0.72f, ch.m); }
    } else if (k == 24) { // ruined palace gateway, overgrown; q0 doors open 0..1
        float a = 1e9f;
        for (int s = -1; s <= 1; s += 2) { a = fminf(a, sdBox(sub(p, V(1.35f * s, 1.4f, 0)), V(0.27f, 1.4f, 0.3f), 0.05f)); a = fminf(a, sdBox(sub(p, V(1.35f * s, 0.15f, 0)), V(0.4f, 0.15f, 0.42f), 0.04f)); a = fminf(a, sdBox(sub(p, V(1.35f * s, 2.75f, 0)), V(0.4f, 0.12f, 0.42f), 0.04f)); }
        v3 r = sub(p, V(0, 2.75f, 0)); float ar = fmaxf(fmaxf(fabsf(len2(r.x, r.y) - 1.32f) - 0.24f, fabsf(r.z) - 0.26f), -r.y);
        float bite = fminf(sdSph(sub(p, V(0.75f, 4.05f, 0)), 0.55f), sdSph(sub(p, V(1.75f, 2.5f, 0.2f)), 0.32f)); a = fminf(a, ar); a = fmaxf(a, -bite);
        a = fminf(a, fmaxf(sdBox(sub(p, V(-2.75f, 0.85f, -0.1f)), V(1.15f, 0.85f, 0.2f), 0.03f), p.y - 1.1f - 0.5f * sinf(p.x * 2.3f)));
        a = fminf(a, fmaxf(sdBox(sub(p, V(2.75f, 0.85f, -0.1f)), V(1.15f, 0.85f, 0.2f), 0.03f), p.y - 0.8f + 0.5f * sinf(p.x * 2.9f)));
        U(&h, a * 0.8f, PM(P_ROCKL));
        for (int s = -1; s <= 1; s += 2) { v3 d = rotY(sub(p, V(1.07f * s, 1.3f, 0.02f)), 1.75f * q[0] * s); U(&h, sdBox(add(d, V(0.52f * s, 0, 0)), V(0.5f, 1.25f, 0.05f), 0.02f), PM(P_TRUNK)); U(&h, sdSph(add(d, V(0.88f * s, 0.05f, -0.08f)), 0.07f), M_GOLD); }
        float v = 1e9f;
        for (int i = 0; i < 7; i++) { float x = -1.55f + 0.52f * i, L = 0.5f + 0.45f * fabsf(sinf(i * 2.1f)), y0 = 2.75f + sqrtf(fmaxf(0, 1.75f - x * x * 0.7f)); if (i == 5) continue;
            v3 b = V(x + 0.08f * sinf(i * 3.0f + gtime * 1.6f), y0 - L, 0.36f); v = fminf(v, tube(p, V(x, y0, 0.22f), V(x + 0.1f, y0 - L * 0.5f, 0.42f), b, 0.05f, 0.045f, 0.03f));
            for (int j = 0; j < 3; j++) v = fminf(v, sdEll(sub(p, V(x + 0.09f * ((j & 1) ? 1 : -1), y0 - L * (0.25f + 0.33f * j), 0.4f)), V(0.13f, 0.085f, 0.06f))); }
        v = fminf(v, sdEll(sub(p, V(-1.3f, 2.98f, 0.05f)), V(0.5f, 0.24f, 0.42f))); v = fminf(v, sdEll(sub(p, V(1.5f, 0.12f, 0.45f)), V(0.45f, 0.28f, 0.28f))); v = fminf(v, sdEll(sub(p, V(-1.75f, 0.12f, 0.5f)), V(0.55f, 0.34f, 0.3f)));
        U(&h, v * 0.85f, PM(P_GREEN));
    } else if (k == 25) { // skeleton guard standing at attention with a spear; q0 skull still on
        float b = sdCap(p, V(0, 0.72f, 0), V(0, 1.42f, 0), 0.045f);
        b = fminf(b, sdEll(sub(p, V(0, 0.74f, 0)), V(0.17f, 0.09f, 0.1f)));
        for (int i = 0; i < 4; i++) { v3 r = sub(p, V(0, 0.98f + 0.11f * i, 0.03f)); b = fminf(b, sdTorus(V(r.x, r.y - 0.25f * r.z, r.z * 1.35f), 0.15f + 0.02f * i, 0.026f) * 0.75f); }
        v3 m = V(fabsf(p.x), p.y, p.z);
        b = fminf(b, sdCap(m, V(0.04f, 1.4f, 0), V(0.26f, 1.38f, 0), 0.04f));
        b = fminf(b, fminf(sdCap(m, V(0.1f, 0.7f, 0), V(0.13f, 0.38f, 0.03f), 0.042f), sdCap(m, V(0.13f, 0.38f, 0.03f), V(0.13f, 0.05f, 0), 0.036f)));
        b = fminf(b, sdEll(sub(m, V(0.13f, 0.04f, 0.07f)), V(0.06f, 0.04f, 0.12f)));
        b = fminf(b, fminf(sdCap(p, V(-0.26f, 1.38f, 0), V(-0.42f, 1.08f, 0.02f), 0.036f), sdCap(p, V(-0.42f, 1.08f, 0.02f), V(-0.48f, 1.3f, 0.2f), 0.032f)));
        b = fminf(b, fminf(sdCap(p, V(0.26f, 1.38f, 0), V(0.36f, 1.05f, 0), 0.036f), sdCap(p, V(0.36f, 1.05f, 0), V(0.33f, 0.74f, 0.06f), 0.032f)));
        U(&h, b, PM(P_WHITE));
        U(&h, sdCap(p, V(-0.48f, 0.0f, 0.22f), V(-0.48f, 2.0f, 0.22f), 0.025f), PM(P_TRUNK)); U(&h, sdRoundCone(p, V(-0.48f, 2.0f, 0.22f), V(-0.48f, 2.25f, 0.22f), 0.07f, 0.01f), M_GOLD);
        if (q[0] > 0.5f) { sdSkull(sub(p, V(0, 1.44f, 0.02f)), &h); U(&h, fmaxf(sdSph(sub(p, V(0, 1.76f, 0.0f)), 0.26f), -(p.y - 1.84f)), PM(P_RED)); }
        U(&h, sdTorus(sub(p, V(0, 0.8f, 0)), 0.16f, 0.05f), PM(P_RED));
    } else if (k == 26) { // skull with its red cap, tumbling
        sdSkull(add(p, V(0, 0.25f, 0)), &h); U(&h, fmaxf(sdSph(sub(p, V(0, 0.07f, -0.02f)), 0.26f), -(p.y - 0.15f)), PM(P_RED));
    } else if (k == 27) { // music note, q0 colour
        int c = ((int)q[0]) % 3, m = c == 0 ? P_PINK : c == 1 ? P_YELLOW : P_ORANGE;
        U(&h, sdEll(rotZ(p, 0.35f), V(0.13f, 0.1f, 0.07f)), PM(m)); U(&h, sdCap(p, V(0.11f, 0.02f, 0), V(0.11f, 0.5f, 0), 0.026f), PM(m)); U(&h, sdCap(p, V(0.11f, 0.5f, 0), V(0.27f, 0.32f, 0), 0.035f), PM(m));
    } else if (k == 28) { // list of husbands hanging from its rod: q0 length, q1 how many have turned to skulls
        float L = q[0]; U(&h, sdCap(p, V(-0.56f, 0, 0), V(0.56f, 0, 0), 0.05f), PM(P_TRUNK)); U(&h, sdSph(sub(V(fabsf(p.x), p.y, p.z), V(0.6f, 0, 0)), 0.075f), M_GOLD);
        float cz = 0.03f * sinf(p.y * 4.0f + gtime * 3.0f);
        U(&h, sdBox(sub(p, V(0, -L * 0.5f, cz)), V(0.47f, L * 0.5f, 0.012f), 0.01f) * 0.8f, PM(P_CLOTHW)); { v3 r = sub(p, V(0, -L, 0.05f)); U(&h, sdCap(r, V(-0.47f, 0, 0), V(0.47f, 0, 0), 0.075f), PM(P_CLOTHW)); }
        for (int i = 0; i < 4; i++) { float y = -0.36f - 0.52f * i; if (y - 0.2f < -L) break; v3 l = sub(p, V(0.0f, y, 0.045f + cz));
            float a = clampf(q[1] - i, 0, 1), sc = 1 + 0.5f * sinf(3.1416f * a);
            if (a > 0.5f) { hit sh = {1e9f, M_NONE}; float g = 0.8f * sc; v3 w = V(l.x / g, (l.y + 0.17f) / g, l.z / g * 2.2f); sdSkull(w, &sh); U(&h, sh.d * g * 0.42f, sh.m); }
            else { l = mul(l, 1 / sc); int cc = i == 0 ? P_RED : i == 1 ? P_TEAL : i == 2 ? P_ORANGE : P_NAVY; hit n = {1e9f, M_NONE}; v3 m = V(fabsf(l.x), l.y, l.z);
                U(&n, sdEll(l, V(0.16f, 0.17f, 0.05f)), PM(P_SAND)); U(&n, fmaxf(sdEll(sub(l, V(0, 0.06f, 0)), V(0.185f, 0.18f, 0.07f)), -(l.y - 0.06f)), PM(cc)); U(&n, sdSph(sub(l, V(0, 0.1f, 0.065f)), 0.03f), M_GOLD);
                U(&n, sdEll(sub(m, V(0.06f, 0.0f, 0.045f)), V(0.034f, 0.04f, 0.015f)), PM(P_WHITE)); U(&n, sdSph(sub(m, V(0.056f, 0.0f, 0.058f)), 0.016f), PM(P_DARK));
                U(&n, sdCap(m, V(0, -0.055f, 0.05f), V(0.075f + 0.02f * (i & 1), -0.045f + 0.03f * (i & 1), 0.045f), 0.017f), PM(P_DARK)); U(&h, n.d * sc * 0.9f, n.m); } }
    } else if (k == 29) { // plough: from the hand to the point (q0,q1,q2), hook at the far end bends toward q3 side
        v3 e = V(q[0], q[1], q[2]), d = norm(e), n = norm(V(d.y * q[3], -d.x * q[3], 0));
        U(&h, sdCap(p, mul(d, -0.3f), e, 0.042f), PM(P_TRUNK)); U(&h, sdCap(p, add(mul(d, 0.1f), mul(n, 0)), add(mul(d, 0.1f), V(0, 0, 0.12f)), 0.03f), PM(P_TRUNK));
        U(&h, tube(p, e, add(e, add(mul(d, 0.28f), mul(n, 0.12f))), add(e, add(mul(n, 0.5f), mul(d, -0.06f))), 0.07f, 0.07f, 0.02f), M_GOLD);
    } else if (k == 30) { // cow. q0 head down 0..1, q1 head turn, q2 chew phase, q3 crown, q4 party hat, q5 sits up like a person, q6/q7 gaze, q8 eyes, q9 head tilt, q10 grass in mouth, q11 front leg up
        float st = q[5], b; v3 m = V(fabsf(p.x), p.y, p.z), nk, hc;
        if (st > 0.5f) { b = smin(sdEll(sub(p, V(0, 0.45f, -0.02f)), V(0.33f, 0.42f, 0.30f)), sdEll(sub(p, V(0, 0.80f, 0.0f)), V(0.23f, 0.26f, 0.22f)), 0.08f); nk = V(0, 0.9f, 0.02f); hc = V(0, 1.22f, 0.10f); }
        else { b = smin(sdEll(sub(p, V(0, 0.82f, 0.02f)), V(0.29f, 0.29f, 0.54f)), sdEll(sub(p, V(0, 0.80f, -0.32f)), V(0.28f, 0.27f, 0.26f)), 0.08f); nk = V(0, 0.93f, 0.40f); hc = add(nk, mixv(V(0, 0.33f, 0.36f), V(0, -0.56f, 0.50f), q[0])); }
        b = smin(b, sdRoundCone(p, nk, hc, 0.19f, 0.13f), 0.07f); U(&h, b, cowPatch(p));
        float lg = 1e9f, hf = 1e9f;
        if (st > 0.5f) { v3 kn = V(0.24f, 0.22f, 0.36f), ft = V(0.26f, -0.12f, 0.46f), e = V(0.34f, 0.62f, 0.16f), hd = V(0.30f, 0.46f, 0.34f);
            lg = fminf(fminf(sdRoundCone(m, V(0.17f, 0.22f, 0.02f), kn, 0.13f, 0.10f), sdRoundCone(m, kn, ft, 0.10f, 0.075f)), fminf(sdRoundCone(m, V(0.20f, 0.86f, 0.06f), e, 0.09f, 0.075f), sdRoundCone(m, e, hd, 0.075f, 0.06f))); hf = fminf(sdSph(sub(m, V(0.26f, -0.18f, 0.48f)), 0.088f), sdSph(sub(m, V(0.30f, 0.44f, 0.38f)), 0.075f)); }
        else for (int i = -1; i <= 1; i += 2) for (int s = -1; s <= 1; s += 2) { float up = i > 0 && s > 0 ? q[11] : 0; v3 A = V(0.16f * s, 0.72f, 0.34f * i), K = V(0.17f * s, 0.40f + 0.25f * up, 0.34f * i + 0.24f * up + 0.02f), F = V(0.17f * s, 0.10f + 0.62f * up, 0.34f * i + 0.46f * up);
            lg = fminf(lg, fminf(sdRoundCone(p, A, K, 0.115f, 0.075f), sdRoundCone(p, K, F, 0.075f, 0.065f))); hf = fminf(hf, sdRoundCone(p, F, add(F, V(0, -0.05f, 0.01f)), 0.075f, 0.082f)); }
        U(&h, lg, PM(P_WHITE)); U(&h, hf, PM(P_DARK));
        if (st < 0.5f) U(&h, sdEll(sub(p, V(0, 0.55f, -0.24f)), V(0.14f, 0.10f, 0.15f)), PM(P_PINK));
        { float w = 0.16f * sinf(gtime * 3.1f + p.x * 0.0f); v3 a = st > 0.5f ? V(0.1f, 0.2f, -0.25f) : V(0, 0.98f, -0.55f), e = st > 0.5f ? V(0.55f + w, 0.05f, -0.2f) : V(w, 0.42f, -0.76f); U(&h, tube(p, a, add(mixv(a, e, 0.4f), V(0, 0.05f, -0.12f)), e, 0.028f, 0.024f, 0.022f), PM(P_WHITE)); U(&h, sdEll(sub(p, e), V(0.05f, 0.09f, 0.05f)), PM(P_DARK)); }
        v3 l = rotX(rotZ(rotY(sub(p, hc), -q[1]), -q[9]), -0.75f * q[0]); sdCowHead(l, q[2], q[3], q[4], q[8], q[6], q[7], q[10], &h);
        h.d *= 0.92f;
    } else if (k == 31) { // Babylon: blue and gold stepped tower, walls, houses, hanging gardens
        float a = 1e9f, bl = 1e9f, g = 1e9f, gr = 1e9f;
        if (sdBox(sub(p, V(0, 4.6f, 0)), V(4.4f, 5.2f, 4.4f), 0) < 1.0f) for (int i = 0; i < 6; i++) { float w = 3.7f - 0.55f * i, y = 0.65f + 1.3f * i; float d = sdBox(sub(p, V(0, y, 0)), V(w, 0.65f, w), 0.04f); if (i & 1) bl = fminf(bl, d); else a = fminf(a, d);
            g = fminf(g, sdBox(sub(p, V(0, y + 0.62f, 0)), V(w + 0.07f, 0.07f, w + 0.07f), 0.02f));
            if (i < 5) { float c = clampf(roundf(p.x / 0.8f), -floorf(w / 0.8f), floorf(w / 0.8f)); if (fabsf(c) > 0.5f) { v3 q2 = V(p.x - c * 0.8f, p.y, p.z); float r = 0.24f + 0.12f * hash3((int)c, i, 4); gr = fminf(gr, fminf(sdSph(sub(q2, V(0, y + 0.74f, w - 0.22f)), r), sdRoundCone(q2, V(0, y + 0.62f, w + 0.1f), V(0, y + 0.1f - 0.5f * r, w + 0.12f), 0.17f, 0.06f))); } } }
        else a = fminf(a, sdBox(sub(p, V(0, 4.6f, 0)), V(4.4f, 5.2f, 4.4f), 0));
        g = fminf(g, sdBox(sub(p, V(0, 8.4f, 0)), V(0.55f, 0.6f, 0.55f), 0.03f)); bl = fminf(bl, sdBox(sub(p, V(0, 8.3f, 0.55f)), V(0.2f, 0.4f, 0.05f), 0.02f)); g = fminf(g, sdRoundCone(p, V(0, 9.0f, 0), V(0, 9.9f, 0), 0.35f, 0.02f));
        { v3 r = sub(p, V(0, 0, 3.7f)); float y = r.y - (3.9f - 0.0f) * clampf(1.0f - r.z / 2.9f, 0, 1); a = fminf(a, fmaxf(fmaxf(y * 0.6f, fabsf(r.x) - 0.5f), fabsf(r.z - 1.2f) - 1.7f)); }                  // the great stair
        { float cs = 2.1f, cx = roundf(p.x / cs), cz = roundf(p.z / cs); if (fabsf(p.x) < 17.0f && fabsf(p.z) < 9.5f && p.y < 3.8f) for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) { float ix = cx + i, iz = cz + j; if ((fabsf(ix) < 2.5f && fabsf(iz) < 2.6f) || fabsf(ix) > 7.5f || fabsf(iz) > 4.2f || (fabsf(ix) < 0.5f && iz > 0)) continue;
              float ht = 0.6f + 0.85f * hash3((int)ix, (int)iz, 21), w = 0.62f + 0.22f * hash3((int)ix, (int)iz, 22); v3 q2 = V(p.x - ix * cs, p.y, p.z - iz * cs); float d = sdBox(sub(q2, V(0, ht, 0)), V(w, ht, w), 0.03f); int c = (int)(hash3((int)ix, (int)iz, 23) * 4);
              if (c == 0) bl = fminf(bl, d); else a = fminf(a, d);
              g = fminf(g, sdBox(sub(q2, V(0, 2 * ht, 0)), V(w + 0.05f, 0.05f, w + 0.05f), 0.01f)); if (c == 3) { gr = fminf(gr, sdSph(sub(q2, V(0.2f, 2 * ht + 0.12f, 0.2f)), 0.33f)); }
              U(&h, sdBox(sub(V(fabsf(q2.x) - 0.26f, q2.y, q2.z), V(0, ht * 1.3f, w)), V(0.09f, 0.16f, 0.02f), 0.01f), PM(P_DARK)); }
          else a = fminf(a, fmaxf(fmaxf(fabsf(p.x) - 16.6f, fabsf(p.z) - 9.2f), p.y - 3.5f) + 0.3f); }
        { v3 w = sub(p, V(0, 0, 10.2f)); float d = sdBox(sub(w, V(0, 0.8f, 0)), V(17.0f, 0.8f, 0.35f), 0.03f); bl = fminf(bl, d); g = fminf(g, sdBox(sub(w, V(0, 1.45f, 0)), V(17.0f, 0.07f, 0.4f), 0.01f)); a = fminf(a, merlons(sub(w, V(0, 1.6f, 0)), 16.5f, 0.3f, 0.34f)); }
        U(&h, a * 0.9f, PM(P_ROCKL)); U(&h, bl * 0.9f, PM(P_BLANKETB)); U(&h, g, M_GOLD); U(&h, gr * 0.85f, PM(P_GREEN));
    } else if (k == 32) { // palace roof: floor at y = 0, open towards the camera, blue and gold parapet behind
        U(&h, sdBox(sub(p, V(0, -3.2f, -0.2f)), V(3.1f, 3.2f, 2.9f), 0.03f), PM(P_MARBLE));
        U(&h, sdBox(sub(p, V(0, -0.12f, -0.2f)), V(3.16f, 0.07f, 2.96f), 0.02f), M_GOLD);
        for (int i = 0; i < 3; i++) { v3 w = i == 0 ? sub(p, V(0, 0, -2.85f)) : V(p.z + 0.3f, p.y, fabsf(p.x) - 2.95f); if (i == 2) break; float hw = i == 0 ? 3.0f : 2.5f;
            U(&h, sdBox(sub(w, V(0, 0.24f, 0)), V(hw, 0.24f, 0.14f), 0.02f), PM(P_BLANKETB)); U(&h, sdBox(sub(w, V(0, 0.44f, 0)), V(hw, 0.045f, 0.18f), 0.01f), M_GOLD); U(&h, merlons(sub(w, V(0, 0.48f, 0)), hw - 0.1f, 0.11f, 0.17f), PM(P_ROCKL));
            float c = clampf(roundf(w.x / 0.62f), -4, 4); if (i == 0) { v3 r = sub(w, V(c * 0.62f, 0.24f, 0.14f)); float an = atan2f(r.y, r.x), rr = len2(r.x, r.y); U(&h, len2(fmaxf(rr - 0.085f - 0.025f * cosf(an * 8.0f), 0), r.z) - 0.018f, PM(P_WHITE)); U(&h, sdSph(r, 0.045f), PM(P_YELLOW)); } }
        { v3 c = V(fabsf(p.x) - 2.55f, p.y, p.z + 2.35f); U(&h, sdCyl(sub(c, V(0, 0.32f, 0)), 0.3f, 0.26f) - 0.02f, PM(P_ORANGE)); float f = 1e9f; for (int i = 0; i < 6; i++) { float an = i * 1.047f; f = fminf(f, tube(c, V(0, 0.6f, 0), V(0.32f * cosf(an), 1.35f, 0.32f * sinf(an)), V(0.62f * cosf(an), 0.95f + 0.04f * sinf(gtime * 1.7f + i), 0.62f * sinf(an)), 0.05f, 0.10f, 0.015f)); } U(&h, f * 0.8f, PM(P_GREEN)); }
    } else if (k == 33) { // golden throne, seat at 0.5
        U(&h, sdBox(sub(p, V(0, 0.24f, 0)), V(0.52f, 0.20f, 0.42f), 0.05f), M_GOLD); U(&h, sdBox(sub(p, V(0, 0.48f, 0.03f)), V(0.42f, 0.05f, 0.36f), 0.05f), PM(P_RED));
        v3 bk = rotX(sub(p, V(0, 1.15f, -0.42f)), 0.08f); U(&h, sdBox(bk, V(0.50f, 0.75f, 0.06f), 0.05f), M_GOLD); U(&h, sdBox(sub(bk, V(0, -0.02f, 0.07f)), V(0.36f, 0.58f, 0.03f), 0.04f), PM(P_RED));
        v3 m = V(fabsf(p.x), p.y, p.z); U(&h, sdCap(m, V(0.54f, 0.80f, -0.36f), V(0.54f, 0.80f, 0.36f), 0.07f), M_GOLD); U(&h, sdCap(m, V(0.54f, 0.45f, 0.34f), V(0.54f, 0.80f, 0.34f), 0.055f), M_GOLD); U(&h, sdSph(sub(m, V(0.54f, 0.82f, 0.40f)), 0.095f), M_GOLD);
        U(&h, sdSph(sub(m, V(0.48f, 1.98f, -0.45f)), 0.10f), PM(P_BLANKETB)); { v3 c = sub(p, V(0, 2.02f, -0.46f)); float an = atan2f(c.y, c.x); U(&h, fmaxf(len2(c.x, c.y) - 0.24f - 0.05f * cosf(an * 10.0f), fabsf(c.z) - 0.05f) * 0.7f, M_GOLD); U(&h, sdSph(sub(c, V(0, 0, 0.03f)), 0.10f), M_GEM); }
        for (int z = -1; z <= 1; z += 2) U(&h, sdSph(sub(m, V(0.44f, 0.05f, 0.32f * z)), 0.09f), M_GOLD);
    } else if (k == 34) { // birthday cake made of grass; q0 candles lit
        U(&h, sdCyl(sub(p, V(0, 0.03f, 0)), 0.02f, 0.50f) - 0.01f, M_GOLD);
        for (int i = 0; i < 2; i++) { float r = 0.40f - 0.14f * i, y = 0.16f + 0.23f * i; U(&h, sdCyl(sub(p, V(0, y, 0)), 0.10f, r) - 0.015f, PM(P_BARK)); float an = atan2f(p.z, p.x), n = 26 - 8 * i, c = roundf(an * n / 6.2832f) * 6.2832f / n; v3 l = V(len2(p.x, p.z) * cosf(an - c), p.y - y - 0.10f, len2(p.x, p.z) * sinf(an - c));
            U(&h, sdRoundCone(l, V(r - 0.02f, -0.04f, 0), V(r + 0.05f, -0.13f, 0), 0.03f, 0.010f), PM(P_GREEN)); U(&h, sdRoundCone(l, V(r - 0.05f, 0, 0), V(r + 0.01f, 0.11f, 0), 0.026f, 0.004f), PM(P_GREEN)); U(&h, sdRoundCone(l, V(r - 0.16f, 0, 0), V(r - 0.14f, 0.09f, 0.01f), 0.024f, 0.004f), PM(P_LEAF)); U(&h, sdCyl(sub(p, V(0, y + 0.105f, 0)), 0.012f, r), PM(P_GREEN)); }
        for (int i = 0; i < 3; i++) { v3 c = sub(p, V(0.13f * (i - 1), 0.50f, 0.05f * (i & 1))); U(&h, sdCyl(sub(c, V(0, 0.08f, 0)), 0.11f, 0.022f), i & 1 ? PM(P_PINK) : PM(P_WHITE)); if (q[0] > 0.1f) U(&h, sdEll(sub(c, V(0.008f * sinf(gtime * 13.0f + i), 0.24f, 0)), V(0.026f, 0.052f, 0.026f)), PM(P_SUN)); }
        h.d *= 0.85f;
    } else if (k == 35) { // beam of light from the sky: q0 radius
        float r = q[0] * (1 + 0.05f * sinf(p.y * 5.0f + gtime * 40.0f)); U(&h, fmaxf(len2(p.x, p.z) - r, -p.y) * 0.8f, PM(P_SUN)); U(&h, sdTorus(sub(p, V(0, 0.05f, 0)), r * 1.45f, 0.05f), PM(P_SUN));
    } else if (k == 36) { // Daniel's sign: a cow with a crown
        U(&h, sdCap(p, V(0, -1.0f, 0), V(0, 0, 0), 0.035f), PM(P_TRUNK)); v3 b = sub(p, V(0, 0.45f, 0)); U(&h, sdBox(b, V(0.50f, 0.50f, 0.035f), 0.03f), PM(P_TRUNK)); U(&h, sdBox(sub(b, V(0, 0, 0.03f)), V(0.44f, 0.44f, 0.02f), 0.02f), PM(P_SKYBLUE));
        v3 l = sub(b, V(0, -0.08f, 0.055f)); hit c = {1e9f, M_NONE}; sdCowHead(V(l.x / 1.05f, l.y / 1.05f, l.z * 3.2f), 0, 1, 0, 1.1f, 0, 0, 1, &c); U(&h, c.d * 0.30f, c.m);
    } else if (k == 37) { // tray with a feast
        U(&h, sdCyl(p, 0.015f, 0.42f) - 0.015f, M_GOLD); U(&h, sdTorus(sub(p, V(0, 0.03f, 0)), 0.42f, 0.03f), M_GOLD);
        float c = smin(sdEll(sub(p, V(-0.05f, 0.16f, 0)), V(0.22f, 0.15f, 0.17f)), sdEll(sub(V(p.x, p.y, fabsf(p.z)), V(0.12f, 0.15f, 0.12f)), V(0.12f, 0.08f, 0.07f)), 0.04f); U(&h, c, PM(P_THATCH)); U(&h, sdCap(V(p.x, p.y, fabsf(p.z)), V(0.2f, 0.17f, 0.13f), V(0.32f, 0.22f, 0.15f), 0.022f), PM(P_WHITE)); U(&h, sdSph(sub(V(p.x, p.y, fabsf(p.z)), V(0.33f, 0.23f, 0.15f)), 0.034f), PM(P_WHITE));
        for (int i = 0; i < 7; i++) U(&h, sdSph(sub(p, V(-0.27f + 0.06f * (i % 3), 0.07f + 0.05f * (i / 3), 0.20f + 0.03f * (i & 1))), 0.045f), PM(P_PURPLE)); U(&h, sdSph(sub(p, V(-0.28f, 0.08f, -0.17f)), 0.075f), PM(P_RED)); U(&h, sdSph(sub(p, V(0.1f, 0.07f, 0.29f)), 0.065f), PM(P_ORANGE));
    } else if (k == 38) { // handful of grass
        float g = 1e9f; for (int i = 0; i < 9; i++) { float a = i * 2.4f, r = 0.02f + 0.012f * i; g = fminf(g, tube(p, V(0.3f * r * cosf(a), -0.1f, 0.3f * r * sinf(a)), V(r * cosf(a), 0.12f, r * sinf(a)), V(2.4f * r * cosf(a), 0.30f - 0.012f * i, 2.4f * r * sinf(a)), 0.016f, 0.015f, 0.003f)); } U(&h, g, PM(P_GREEN));
    } else if (k == 39) { // loose feather
        float t = clampf((p.y + 0.18f) / 0.36f, 0, 1), w = 0.075f * sqrtf(fmaxf(0.01f, sinf(3.1416f * powf(t, 0.7f)))); float e = p.y - (0.36f * t - 0.18f); v3 c = V(fmaxf(fabsf(p.x) - w, 0), e, p.z - 0.06f * t * t); U(&h, (len(c) - 0.012f) * 0.8f, fabsf(p.x) < 0.01f ? PM(P_SAND) : PM(P_BARK));
    } else if (k == 18) { // a crown on its own
        sdCrownFl(p, &h);
    } else if (k == 5) { // stone pillar that bursts open (q0)
        float burst = q[0];
        v3 c = p; float col = sdCyl(sub(c, V(0, 1.3f, 0)), 1.3f, 0.32f);
        col -= 0.015f * fmaxf(0, sinf(atan2f(c.z, c.x) * 14.0f));
        if (burst > 0.01f) col = fmaxf(col, -(sdSph(sub(c, V(0, 1.2f, 0.3f)), 0.9f * burst)));
        U(&h, col, PM(P_MARBLE));
        U(&h, sdBox(sub(p, V(0, 0.06f, 0)), V(0.45f, 0.06f, 0.45f), 0.02f), PM(P_MARBLE));
        U(&h, sdBox(sub(p, V(0, 2.62f, 0)), V(0.45f, 0.06f, 0.45f), 0.02f), PM(P_MARBLE));
    }
    return h;
}
// 38 snake (green, coiled, head up). q0 rise 0..1, q1 strike 0..1, q2 phase, q3 mouth
static hit sdSnake(v3 p, const float *q) {
    hit h = {1e9f, M_NONE};
    float body = 1e9f, bel = 1e9f;
    v3 prev = V(0.35f, 0.07f, 0.0f);
    const int N = 18;
    v3 pts[19]; pts[0] = prev;
    for (int i = 1; i <= N; i++) {
        float s = (float)i / N;
        float a = s * 9.0f + q[2];
        float r = 0.35f * (1.0f - 0.75f * s);
        v3 pt = V(r * cosf(s * 7.0f), 0.07f + 0.5f * q[0] * sstep(0.55f, 1.0f, s), r * sinf(s * 7.0f));
        pt.z += 0.6f * q[1] * sstep(0.7f, 1.0f, s) + 0.03f * sinf(a);
        pts[i] = pt;
        body = smin(body, sdCap(p, prev, pt, 0.07f - 0.025f * s), 0.03f);
        prev = pt;
    }
    U(&h, body, PM(P_GRASS));
    v3 hc = add(pts[N], V(0, 0.03f, 0.06f));
    v3 hp = sub(p, hc);
    U(&h, sdEll(hp, V(0.09f, 0.06f, 0.13f)), PM(P_GRASS));
    for (int s = -1; s <= 1; s += 2) { U(&h, sdSph(sub(hp, V(0.055f * s, 0.035f, 0.05f)), 0.025f), PM(P_YELLOW)); U(&h, sdSph(sub(hp, V(0.06f * s, 0.04f, 0.065f)), 0.012f), PM(P_DARK)); }
    if (q[3] > 0.05f) U(&h, sdCap(hp, V(0, -0.02f, 0.12f), V(0, -0.02f, 0.24f), 0.008f), PM(P_RED));
    return h;
}
// 39 cartoon goat (white, curved horns, beard). q0 head bob
static hit sdGoat(v3 p, const float *q) {
    hit h = {1e9f, M_NONE};
    U(&h, sdEll(sub(p, V(0, 0.62f, 0)), V(0.24f, 0.22f, 0.42f)), PM(P_WHITE));
    for (int a = -1; a <= 1; a += 2) for (int b = -1; b <= 1; b += 2) {
        v3 top = V(0.14f * a, 0.55f, 0.28f * b), bot = V(0.14f * a, 0.06f, 0.28f * b);
        U(&h, sdCap(p, top, bot, 0.055f), PM(P_WHITE));
        U(&h, sdCyl(sub(p, V(0.14f * a, 0.04f, 0.28f * b)), 0.04f, 0.06f), PM(P_GREY));
    }
    v3 nk = V(0, 0.85f + 0.03f * q[0], 0.42f);
    U(&h, sdCap(p, V(0, 0.7f, 0.3f), nk, 0.12f), PM(P_WHITE));
    v3 hp = sub(p, nk);
    U(&h, sdRoundCone(hp, V(0, 0.02f, 0), V(0, -0.08f, 0.22f), 0.13f, 0.08f), PM(P_WHITE));
    U(&h, sdSph(sub(hp, V(0, -0.1f, 0.28f)), 0.05f), PM(P_PINK));
    for (int s = -1; s <= 1; s += 2) {
        U(&h, sdSph(sub(hp, V(0.08f * s, 0.07f, 0.1f)), 0.03f), PM(P_DARK));
        // horns curving back
        v3 a0 = V(0.06f * s, 0.12f, -0.02f), a1 = V(0.1f * s, 0.28f, -0.12f), a2 = V(0.13f * s, 0.22f, -0.3f);
        U(&h, smin(sdCap(hp, a0, a1, 0.035f), sdCap(hp, a1, a2, 0.025f), 0.02f), PM(P_SAND));
        U(&h, sdEll(rotZ(sub(hp, V(0.15f * s, 0.02f, -0.02f)), 0.6f * s), V(0.1f, 0.03f, 0.05f)), PM(P_WHITE)); // ears
    }
    U(&h, sdRoundCone(hp, V(0, -0.14f, 0.18f), V(0, -0.3f, 0.15f), 0.04f, 0.015f), PM(P_GREY)); // beard
    U(&h, sdCap(p, V(0, 0.75f, -0.4f), V(0, 0.92f, -0.5f), 0.04f), PM(P_WHITE)); // tail
    return h;
}
// 31 cartoon sun (radius 1)
static hit sdSun(v3 p) {
    hit h = {1e9f, M_NONE};
    float a = atan2f(p.y, p.x);
    float w = 0.025f * sinf(a * 14.0f + gtime * 3.0f) + 0.015f * sinf(a * 23.0f - gtime * 5.0f);
    U(&h, len(p) - 1.0f - w, PM(P_SUN));
    return h;
}
// 32 puffy cloud (about 2 x 0.8). prm = seed
static hit sdPuff(v3 p, float seed) {
    hit h = {1e9f, M_NONE};
    float d = sdEll(sub(p, V(0, 0.15f, 0)), V(1.0f, 0.28f, 0.5f));
    for (int i = 0; i < 6; i++) {
        float r1 = hash3(i, (int)seed, 3), r2 = hash3(i, (int)seed, 7), r3 = hash3(i, (int)seed, 11);
        v3 c = V(-0.8f + 1.6f * (i + 0.5f * r1) / 6.0f, 0.3f + 0.25f * r2, (r3 - 0.5f) * 0.4f);
        float r = 0.3f + 0.25f * r2 * (1.0f - fabsf(c.x) * 0.5f);
        d = smin(d, sdSph(sub(p, c), r), 0.12f);
    }
    d = fmaxf(d, -p.y + 0.02f) * 0.7f;
    U(&h, d, PM(P_CLOUD));
    return h;
}

// =====================================================================================
//                                   SCENE / OBJECTS
// =====================================================================================
static int HQ = 0;   // high quality look, set by the environment variable HQ
typedef struct { int type; v3 pos; float yaw, pitch, s; float prm; float q[65]; int nq; float bound; v3 bc; dogRig rig; } obj;
#define MAXOBJ 64
static obj objs[MAXOBJ]; static int nobj;

static inline v3 toLocal(const obj *o, v3 p) { v3 v = sub(p, o->pos); v = rotY(v, -o->yaw); v = rotX(v, -o->pitch); if (o->type == 21) v = rotZ(v, -o->q[64]); return mul(v, 1.0f / o->s); }

static hit objSDF(const obj *o, v3 lp) {
    switch (o->type) {
        case 20: return sdDog(lp, &DS[(int)o->prm], &o->rig, o->q);
        case 21: case 27: return sdCharacter(lp, o->q, (int)o->prm);
        case 22: { int n = (int)o->q[3]; return sdChain(lp, V(0, 0, 0), V(o->q[0], o->q[1], o->q[2]), n < 2 ? 2 : n, o->q[4], o->q[5], o->q[6]); }
        case 23: return sdCradle(lp, o->prm);
        case 24: return sdTorch(lp);
        case 25: return sdAnvil(lp);
        case 26: return sdChariot(lp);
        case 28: return sdBaby(lp);
        case 29: return sdBundle(lp);
        case 30: return sdHanuman(lp, o->q);
        case 31: return sdSun(lp);
        case 32: return sdPuff(lp, o->prm);
        case 33: return sdBakunawa(lp, o->q);
        case 34: return sdMoon(lp);
        case 35: return sdShesha(lp, o->q);
        case 36: return sdBundle2(lp, o->prm);
        case 37: return sdProp37(lp, o->prm, o->q);
        case 38: return sdSnake(lp, o->q);
        case 39: return sdGoat(lp, o->q);
    }
    hit h = {1e9f, M_NONE}; return h;
}

// ------------------------------- environments -------------------------------------
static float terrainH(float x, float z); // forward
static hit envSDF(v3 p);

static hit mapScene(v3 p, int *which) {
    hit best = envSDF(p); *which = -1;
    for (int i = 0; i < nobj; i++) {
        obj *o = &objs[i];
        v3 lp = toLocal(o, p);
        float bl = len(sub(lp, o->bc)) - o->bound;
        if (bl > 0.1f) { float dd = bl * o->s; if (dd < best.d) { best.d = dd; best.m = M_NONE; *which = -2; } continue; }
        hit h = objSDF(o, lp);
        h.d *= o->s;
        if (h.d < best.d) { best = h; *which = i; }
    }
    return best;
}

// ---------- environment library ----------
// scene ids: 1 Gelert chamber, 2 Ithaca courtyard, 3 underworld river, 4 cave mouth (Qitmir), 5 Caucasus peak, 6 Himalaya ridge, 7 heaven gate, 8 forge, 9 tomb, 0 test ground
static float stoneWall(v3 p, float base) { // brick displacement
    float row = floorf(p.y / 0.28f);
    float off = fmodf(row, 2.0f) * 0.25f;
    float bx = fabsf(fmodf(fabsf(p.x + p.z + off), 0.5f) - 0.25f), by = fabsf(fmodf(p.y, 0.28f) - 0.14f);
    float mortar = sstep(0.225f, 0.245f, bx) + sstep(0.12f, 0.135f, by);
    return base + 0.012f * clampf(mortar, 0, 1) - 0.006f * vnoise(mul(p, 9.0f));
}
static float terrainH(float x, float z) {
    switch (scene) {
        case 5: { // Caucasus peak: summit plateau near origin, falls away
            float r = len2(x, z);
            float h = -0.35f * r * r * 0.18f - 0.25f * fmaxf(r - 2.5f, 0) * 1.2f;
            h += 0.5f * (fbm2(x * 0.35f, z * 0.35f) - 0.5f) + 0.12f * (n2(x * 2.0f, z * 2.0f) - 0.5f);
            return h;
        }
        case 6: { // Himalaya ridge path: ridge along z, slope up toward -z
            float h = -0.18f * z - 0.6f * fabsf(x) * fabsf(x) * 0.25f;
            h += 0.35f * (fbm2(x * 0.4f, z * 0.4f) - 0.5f);
            float path = sstep(0.9f, 0.0f, fabsf(x + 0.2f * sinf(z * 0.3f)));
            h -= 0.05f * path;
            return h;
        }
        case 2: return 0.03f * (fbm2(x * 1.5f, z * 1.5f) - 0.5f);
        case 4: return 0.06f * (fbm2(x * 0.8f, z * 0.8f) - 0.5f) + 0.04f * sstep(0.5f, 4.0f, z) * z * 0.2f;
        default: return 0.0f;
    }
}
static hit envSDF(v3 p) {
    hit h = {1e9f, M_NONE};
    switch (scene) {
    case 0: U(&h, p.y, M_DIRT); break;
    case 11: { // Greek mountain peak at dusk (Kronos)
        float r = len2(p.x, p.z + 1.0f);
        float g = -0.35f * powf(fmaxf(r - 3.2f, 0.0f), 1.3f) + 0.06f * sinf(p.x * 1.7f) * sinf(p.z * 1.3f);
        U(&h, (p.y - g) * 0.7f, PM(P_PEAK));
        for (int i = 0; i < 4; i++) {
            float cx = -2.4f + i * 1.6f, cz = -3.4f + (i % 2) * 0.4f, ch = (i == 2) ? 0.6f : 1.4f;
            v3 q = sub(p, V(cx, 0, cz));
            float col = sdCyl(sub(q, V(0, ch * 0.5f, 0)), ch * 0.5f, 0.16f);
            col -= 0.012f * fmaxf(0, sinf(atan2f(q.z, q.x) * 12.0f));
            col = fminf(col, sdBox(sub(q, V(0, 0.05f, 0)), V(0.24f, 0.05f, 0.24f), 0.01f));
            if (i != 2) col = fminf(col, sdBox(sub(q, V(0, ch + 0.05f, 0)), V(0.24f, 0.05f, 0.24f), 0.01f));
            U(&h, col, PM(P_MARBLE));
        }
        U(&h, sdBox(sub(p, V(-1.6f, 1.55f, -3.3f)), V(1.0f, 0.08f, 0.3f), 0.02f), PM(P_MARBLE));
        for (int i = 0; i < 9; i++) {
            float a = i * 0.7f + 2.2f, rr = 3.0f + 0.4f * hash3(i, 1, 2);
            v3 tc = V(rr * cosf(a), 0, -1.0f + rr * sinf(a));
            tc.y = -0.35f * powf(fmaxf(rr - 3.2f, 0.0f), 1.3f);
            float hh = 0.5f + 0.3f * hash3(i, 2, 3);
            U(&h, sdEll(sub(p, add(tc, V(0, hh * 0.6f, 0))), V(0.1f, hh * 0.6f, 0.1f)), PM(P_CYPRESS));
        }
        break; }
    case 12: { // dawn forest mountain (baby Hanuman)
        float g = 0.25f * sinf(p.x * 0.35f + 1.0f) * sinf(p.z * 0.3f) - 0.06f * fmaxf(len2(p.x, p.z) - 2.5f, 0.0f);
        U(&h, (p.y - g) * 0.8f, PM(P_GRASS));
        U(&h, sdBox(sub(p, V(0, 0.15f, 0)), V(0.75f, 0.2f, 0.55f), 0.25f), PM(P_ROCKL));
        { float cs = 1.7f; float cx = floorf(p.x / cs), cz = floorf(p.z / cs); float best = 1e9f, bt = 1e9f;
          for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) {
            int ix = (int)cx + i, iz = (int)cz + j;
            float ox = (ix + 0.2f + 0.6f * hash3(ix, iz, 5)) * cs, oz = (iz + 0.2f + 0.6f * hash3(ix, iz, 6)) * cs;
            if (len2(ox, oz) < 2.2f || (oz > 0.5f && fabsf(ox) < 3.5f) || hash3(ix, iz, 9) < 0.25f) continue;
            float gy = 0.25f * sinf(ox * 0.35f + 1.0f) * sinf(oz * 0.3f) - 0.06f * fmaxf(len2(ox, oz) - 2.5f, 0.0f);
            float th = 0.35f + 0.25f * hash3(ix, iz, 7), rr = 0.32f + 0.15f * hash3(ix, iz, 8);
            bt = fminf(bt, sdCap(p, V(ox, gy, oz), V(ox, gy + th, oz), 0.05f));
            best = smin(best, sdSph(sub(p, V(ox, gy + th + rr * 0.7f, oz)), rr), 0.05f);
            best = smin(best, sdSph(sub(p, V(ox + rr * 0.45f, gy + th + rr * 0.45f, oz)), rr * 0.7f), 0.05f);
          }
          U(&h, best * 0.9f, PM(P_TREE)); U(&h, bt, PM(P_TRUNK)); }
        break; }
    case 13: { // night beach with a stilt-house village (Bakunawa)
        float g = SP[2] > 0.5f ? 0.0f : -0.3f + 0.3f * (-p.x - 3.0f) + 0.35f * sstep(3.0f, 6.0f, p.z) * sstep(1.0f, -2.0f, p.x);
        U(&h, (p.y - fminf(g, 0.5f)) * 0.6f, PM(P_SAND));
        for (int i = 0; i < 5; i++) {
            v3 hc = V(-3.4f - (i % 3) * 1.5f, 0.0f, 2.0f - i * 1.6f);
            v3 q = sub(p, hc);
            if (len(sub(q, V(0, 0.6f, 0))) > 1.6f) continue;
            float poles = 1e9f;
            for (int a = -1; a <= 1; a += 2) for (int b = -1; b <= 1; b += 2) poles = fminf(poles, sdCap(q, V(0.35f * a, -0.5f, 0.3f * b), V(0.35f * a, 0.6f, 0.3f * b), 0.04f));
            U(&h, poles, PM(P_TRUNK));
            float body = sdBox(sub(q, V(0, 0.85f, 0)), V(0.45f, 0.28f, 0.38f), 0.02f);
            float win = sdBox(sub(q, V(0.46f, 0.88f, 0.0f)), V(0.03f, 0.1f, 0.12f), 0.0f);
            U(&h, fmaxf(body, -win), PM(P_HUT)); U(&h, win, PM(P_WINDOW));
            v3 rq = sub(q, V(0, 1.12f, 0));
            float roof = fmaxf(fabsf(rq.x) * 0.8f + rq.y - 0.4f, fmaxf(-rq.y, fabsf(rq.z) - 0.5f));
            U(&h, roof * 0.7f, PM(P_THATCH));
        }
        for (int i = 0; i < 3; i++) {
            v3 b = V(-2.6f - i * 2.1f, -0.05f, -3.0f + i * 3.4f);
            v3 t = add(b, V(0.35f, 1.9f, 0.1f));
            if (len(sub(p, mul(add(b, t), 0.5f))) > 2.0f) continue;
            U(&h, sdCap(p, b, t, 0.06f), PM(P_TRUNK));
            for (int k = 0; k < 6; k++) { float a = k * 1.047f + i; v3 l = sub(p, add(t, V(0.45f * cosf(a), -0.1f, 0.45f * sinf(a)))); l = rotY(l, a);
                U(&h, sdEll(l, V(0.5f, 0.04f, 0.13f)), PM(P_PALM)); }
        }
        break; }
    case 14: break;
    case 15: U(&h, p.y, PM(P_BLACK)); break;
    case 17: { // Egyptian desert at sunset: dunes + pyramids + palms
        float g = 0.25f * sinf(p.x * 0.4f + 0.7f) * sinf(p.z * 0.35f) + 0.12f * sinf(p.x * 1.1f - p.z * 0.7f);
        U(&h, (p.y - g) * 0.8f, PM(P_SAND));
        if (SP[3] < 0.5f) for (int i = 0; i < 3; i++) {
            v3 c = V(-9.0f + i * 7.5f, 0, -22.0f - i * 6.0f); float s = 5.0f + 2.0f * (i == 1);
            v3 q = sub(p, c); q.x = fabsf(q.x); q.z = fabsf(q.z);
            float pyr = fmaxf(fmaxf(q.x, q.z) * 1.0f + q.y - s, -q.y) * 0.7f;
            U(&h, pyr, PM(P_ROCKL));
        }
        for (int i = 0; i < 3; i++) {
            v3 b = V(3.5f + i * 1.3f, 0.0f, -4.0f - i * 2.5f);
            v3 t = add(b, V(-0.3f, 2.1f, 0.0f));
            if (len(sub(p, mul(add(b, t), 0.5f))) > 2.2f) continue;
            U(&h, sdCap(p, b, t, 0.08f), PM(P_TRUNK));
            for (int k = 0; k < 6; k++) { float a = k * 1.047f + i; v3 l = sub(p, add(t, V(0.5f * cosf(a), -0.1f, 0.5f * sinf(a)))); l = rotY(l, a);
                U(&h, sdEll(l, V(0.55f, 0.04f, 0.14f)), PM(P_PALM)); }
        }
        break; }
    case 18: { // Welsh riverbank: green meadow cut by a river, round trees
        float river = sstep(1.6f, 0.9f, fabsf(p.z + 3.0f));
        float g = 0.15f * sinf(p.x * 0.5f) * sinf(p.z * 0.4f + 1.0f) - 0.5f * river;
        U(&h, (p.y - g) * 0.8f, river > 0.6f ? PM(P_SAND) : PM(P_GRASS));
        if (HQ && p.y - g < 0.40f && p.z > -8.0f) {               // real tufts and small flowers
            float cs = 0.30f, cx = floorf(p.x / cs), cz = floorf(p.z / cs), best = 0.29f, fl = 0.29f; int fm = P_WHITE;
            for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) { int a = (int)cx + i, b = (int)cz + j; float r0 = hash3(a, b, 11); if (r0 > 0.80f) continue;
                float ox = (a + 0.2f + 0.6f * hash3(a, b, 12)) * cs, oz = (b + 0.2f + 0.6f * hash3(a, b, 13)) * cs; if (sstep(1.6f, 0.9f, fabsf(oz + 3.0f)) > 0.3f) continue;
                float gy = 0.15f * sinf(ox * 0.5f) * sinf(oz * 0.4f + 1.0f), H0 = 0.05f + 0.08f * hash3(a, b, 14), sw = 0.035f * sinf(gtime * 2.1f + ox * 1.7f + oz);
                v3 l = V(p.x - ox, p.y - gy, p.z - oz); if (len(V(l.x, l.y - 0.1f, l.z)  ) > 0.36f) { best = fminf(best, len(V(l.x, l.y - 0.1f, l.z)) - 0.22f); continue; }
                for (int k = 0; k < 5; k++) { float an = k * 1.2566f + r0 * 9.0f, hh = H0 * (0.7f + 0.5f * hash3(a + k, b, 15)); v3 tip = V((0.055f + 0.05f * r0) * cosf(an) + sw, hh, (0.055f + 0.05f * r0) * sinf(an)); best = fminf(best, sdRoundCone(l, V(0.015f * cosf(an), -0.02f, 0.015f * sinf(an)), tip, 0.011f, 0.002f)); }
                if (r0 < 0.07f) { v3 c = V(sw * 1.4f, H0 + 0.09f, 0); best = fminf(best, sdCap(l, V(0, 0, 0), c, 0.007f)); v3 q = sub(l, c); float pa = atan2f(q.z, q.x); float d = sdEll(q, V(0.052f + 0.012f * cosf(pa * 5.0f), 0.016f, 0.052f + 0.012f * cosf(pa * 5.0f))) * 0.7f; float ce = sdSph(sub(q, V(0, 0.012f, 0)), 0.018f); if (d < fl) { fl = d; fm = hash3(a, b, 16) > 0.5f ? P_WHITE : P_PINK; } if (ce < fl) { fl = ce; fm = P_YELLOW; } } }
            U(&h, best * 0.8f, PM(P_LEAF)); U(&h, fl, PM(fm)); }
        { float cs = 2.2f; float cx = floorf(p.x / cs), cz = floorf(p.z / cs); float best = 1e9f, bt = 1e9f;
          for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) {
            int ix = (int)cx + i, iz = (int)cz + j;
            float ox = (ix + 0.2f + 0.6f * hash3(ix, iz, 5)) * cs, oz = (iz + 0.2f + 0.6f * hash3(ix, iz, 6)) * cs;
            if (fabsf(oz + 3.0f) < 2.0f || len2(ox, oz) < 3.0f || oz > 2.0f || hash3(ix, iz, 9) < 0.35f) continue;
            float th = 0.5f + 0.3f * hash3(ix, iz, 7), rr = 0.45f + 0.2f * hash3(ix, iz, 8);
            bt = fminf(bt, sdCap(p, V(ox, 0, oz), V(ox, th, oz), 0.07f));
            best = smin(best, sdSph(sub(p, V(ox, th + rr * 0.7f, oz)), rr), 0.05f);
          }
          U(&h, best * 0.9f, PM(P_TREE)); U(&h, bt, PM(P_TRUNK)); }
        break; }
    case 19: { // Indian palace courtyard at dusk: stone floor, facade with doorway and steps
        U(&h, p.y, PM(P_MARBLE));
        v3 q = sub(p, V(0, 0, -2.6f));
        float wall = sdBox(sub(q, V(0, 2.2f, -0.3f)), V(4.5f, 2.2f, 0.3f), 0.02f);
        float door = fminf(sdBox(sub(q, V(0, 1.2f, -0.3f)), V(0.9f, 1.2f, 0.6f), 0.0f), sdCyl(sub(rotX(q, 1.5708f), V(0, -0.3f, -2.4f)), 0.6f, 0.9f));
        wall = fmaxf(wall, -door);
        U(&h, wall, PM(P_ROCKL));
        U(&h, sdBox(sub(q, V(0, 4.45f, -0.2f)), V(4.7f, 0.12f, 0.45f), 0.02f), PM(P_SAND));
        for (int i = 0; i < 3; i++) U(&h, sdBox(sub(q, V(0, 0.07f + i * 0.14f, 0.55f - i * 0.25f)), V(1.6f - i * 0.2f, 0.07f, 0.25f), 0.01f), PM(P_MARBLE));
        for (int s = -1; s <= 1; s += 2) for (int k = 0; k < 2; k++) {
            v3 c = sub(q, V(s * (1.4f + k * 1.6f), 0, 0.15f));
            U(&h, sdCyl(sub(c, V(0, 1.9f, 0)), 1.9f, 0.22f) - 0.01f * fmaxf(0, sinf(atan2f(c.z, c.x) * 12.0f)), PM(P_MARBLE));
        }
        U(&h, sdBox(sub(q, V(0, 1.2f, -0.55f)), V(0.9f, 1.2f, 0.05f), 0.0f), PM(P_WINDOW)); // warm light inside
        break; }
    case 20: { // snowy Norse hill at night: soft drifts, a few dark pines
        float g = 0.2f * sinf(p.x * 0.4f + 0.5f) * sinf(p.z * 0.35f) - 0.04f * fmaxf(len2(p.x, p.z) - 3.0f, 0.0f);
        U(&h, (p.y - g) * 0.8f, PM(P_CLOUD));
        { float cs = 2.6f; float cx = floorf(p.x / cs), cz = floorf(p.z / cs); float best = 1e9f;
          for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) {
            int ix = (int)cx + i, iz = (int)cz + j;
            float ox = (ix + 0.2f + 0.6f * hash3(ix, iz, 5)) * cs, oz = (iz + 0.2f + 0.6f * hash3(ix, iz, 6)) * cs;
            if (len2(ox, oz) < 4.0f || oz > 1.0f || hash3(ix, iz, 9) < 0.4f) continue;
            float th = 1.2f + 0.8f * hash3(ix, iz, 7);
            v3 q = sub(p, V(ox, 0, oz));
            best = fminf(best, fmaxf(len2(q.x, q.z) * (th / 0.55f) + q.y - th, -q.y));
          }
          U(&h, best * 0.5f, PM(P_CYPRESS)); }
        break; }
    case 10: { // cartoon sea of clouds
        float b = 0.35f * sinf(p.x * 0.9f) * sinf(p.z * 0.7f) + 0.2f * sinf(p.x * 2.1f + 1.3f) * sinf(p.z * 1.7f + 0.4f);
        float lumps = 0.0f;
        { float cx = floorf(p.x / 1.6f), cz = floorf(p.z / 1.6f); float m = 1e9f;
          for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) { float ox = (cx + i + 0.2f + 0.6f * hash3((int)cx + i, (int)cz + j, 1)) * 1.6f, oz = (cz + j + 0.2f + 0.6f * hash3((int)cx + i, (int)cz + j, 2)) * 1.6f;
            float r = 0.7f + 0.5f * hash3((int)cx + i, (int)cz + j, 3); m = smin(m, len(V(p.x - ox, p.y - b, p.z - oz)) - r, 0.4f); }
          lumps = m; }
        U(&h, smin(p.y - b + 0.3f, lumps, 0.3f) * 0.8f, PM(P_CLOUD)); break; }
    case 1: { // stone chamber
        float back = p.z + 2.6f, side = p.x + 3.0f, side2 = 3.6f - p.x;
        back = stoneWall(p, back); side = stoneWall(V(p.z, p.y, p.x), side); side2 = stoneWall(V(p.z, p.y, p.x), side2);
        // window in left wall
        float win = sdBox(sub(p, V(-3.0f, 2.1f, -0.6f)), V(0.4f, 0.75f, 0.45f), 0.0f);
        win = fminf(win, sdCyl(rotZ(sub(p, V(-3.0f, 2.85f, -0.6f)), 1.5708f), 0.4f, 0.45f));
        side = fmaxf(side, -win);
        h.d = 1e9f; h.m = M_NONE;
        U(&h, p.y, M_WOOD);
        U(&h, back, M_STONE); U(&h, side, M_STONE); U(&h, side2, M_STONE);
        U(&h, 4.2f - p.y, M_STONE); // ceiling
        // wooden beams
        for (int k = -1; k <= 2; k++) U(&h, sdBox(sub(p, V(k * 1.6f, 4.05f, -0.5f)), V(0.12f, 0.15f, 3.5f), 0.01f), M_WOOD);
        // rug
        U(&h, sdBox(sub(p, V(0.2f, 0.0f, -0.4f)), V(1.3f, 0.012f, 0.9f), 0.005f), M_CLOTH2);
        // bench + table
        U(&h, sdBox(sub(p, V(2.6f, 0.45f, -2.0f)), V(0.6f, 0.04f, 0.35f), 0.02f), M_WOOD);
        U(&h, sdBox(sub(V(fabsf(p.x - 2.6f), p.y, fabsf(p.z + 2.0f)), V(0.5f, 0.22f, 0.27f)), V(0.04f, 0.22f, 0.04f), 0.01f), M_WOOD);
        // hanging banner
        U(&h, sdBox(sub(p, V(1.1f, 2.3f, -2.55f)), V(0.45f, 0.9f, 0.02f), 0.005f), M_CLOTH);
        break; }
    case 2: { // Ithaca courtyard at dusk
        U(&h, p.y - terrainH(p.x, p.z), M_DIRT);
        // palace wall with doorway
        float wall = sdBox(sub(p, V(0, 1.6f, -3.2f)), V(6.0f, 1.6f, 0.3f), 0.02f);
        wall = fmaxf(wall, -sdBox(sub(p, V(-1.2f, 1.1f, -3.2f)), V(0.6f, 1.1f, 0.5f), 0.0f));
        U(&h, stoneWall(p, wall), M_STONE);
        // columns
        for (int k = -2; k <= 2; k++) {
            v3 c = sub(p, V(k * 1.5f + 0.8f, 0, -2.5f));
            float dc = sdCyl(sub(c, V(0, 1.4f, 0)), 1.4f, 0.17f);
            float a = atan2f(c.z, c.x); dc += 0.012f * fabsf(sinf(a * 8.0f));
            dc = fminf(dc, sdBox(sub(c, V(0, 2.85f, 0)), V(0.28f, 0.07f, 0.28f), 0.01f));
            dc = fminf(dc, sdBox(sub(c, V(0, 0.06f, 0)), V(0.26f, 0.06f, 0.26f), 0.01f));
            U(&h, dc, M_MARBLE);
        }
        U(&h, sdBox(sub(p, V(0, 3.05f, -2.5f)), V(4.0f, 0.15f, 0.35f), 0.02f), M_MARBLE); // architrave
        // dung/hay heap
        float heap = sdEll(sub(p, V(0.0f, 0.0f, 0.0f)), V(1.05f, 0.28f, 0.8f));
        if (heap < 0.1f) heap -= 0.035f * vnoise(mul(p, 7.0f)) + 0.012f * vnoise(mul(p, 25.0f));
        U(&h, heap * 0.6f, M_HAY);
        // olive tree
        v3 t = sub(p, V(3.2f, 0, -1.2f));
        float trunk = sdRoundCone(t, V(0, 0, 0), V(0.25f, 1.6f, 0.1f), 0.17f, 0.09f);
        trunk = fminf(trunk, sdRoundCone(t, V(0.25f, 1.6f, 0.1f), V(-0.3f, 2.3f, 0.0f), 0.09f, 0.05f));
        trunk -= 0.02f * vnoise(mul(t, 12.0f));
        U(&h, trunk, M_WOOD);
        float crown = sdEll(sub(t, V(0.0f, 2.45f, 0.0f)), V(1.2f, 0.65f, 1.0f));
        if (crown < 0.3f) crown -= 0.22f * fbm(mul(t, 4.0f));
        U(&h, crown * 0.7f, M_PLANT);
        // amphora
        v3 am = sub(p, V(-2.2f, 0, -1.9f));
        U(&h, sdRoundCone(am, V(0, 0.15f, 0), V(0, 0.55f, 0), 0.12f, 0.2f), M_CLOTH2);
        break; }
    case 3: { // underworld river cavern
        // river bed far below water level 0, banks
        float bank = p.y - (0.25f * sstep(1.2f, 2.2f, fabsf(p.x - 0.0f)) + 0.15f * fbm2(p.x * 0.8f, p.z * 0.8f)) + 0.35f;
        U(&h, bank, M_ROCK);
        // cavern ceiling and walls
        float cav = 7.0f - len2(p.x * 0.55f, p.y - 1.0f);
        cav += 0.9f * (fbm(mul(p, 0.35f)) - 0.5f);
        U(&h, cav * 0.8f, M_ROCK);
        // stalactites
        v3 sq = V(fmodf(fabsf(p.x) + 1.0f, 2.2f) - 1.1f, p.y, fmodf(fabsf(p.z) + 1.3f, 2.6f) - 1.3f);
        float st = sdRoundCone(sq, V(0, 6.5f, 0), V(0, 4.3f + 1.0f * hash3((int)(p.x / 2.2f), 3, (int)(p.z / 2.6f)), 0), 0.35f, 0.02f);
        U(&h, st, M_ROCK);
        break; }
    case 4: { // rocky cliff with a cave mouth (Qitmir)
        float ground = p.y - terrainH(p.x, p.z);
        U(&h, ground, M_SAND);
        float cz = -0.2f + 0.35f * (fbm(V(p.x * 0.5f, p.y * 0.5f, 3.0f)) - 0.5f) + 0.06f * p.y;
        float cliff = (p.z - cz);                                    // solid behind z = cz
        cliff = fmaxf(cliff, p.y - (4.2f + 1.2f * fbm(V(p.x * 0.35f, 7.0f, 0.0f))));
        cliff += 0.12f * (vnoise(mul(p, 2.2f)) - 0.5f) + 0.05f * (vnoise(mul(p, 6.0f)) - 0.5f);
        cliff -= 0.08f * fabsf(sinf(p.y * 2.6f + 1.5f * vnoise(mul(p, 1.1f))));   // rock strata ledges
        v3 mp = sub(p, V(0.0f, 0.0f, -0.5f));
        float mouth = fmaxf(len2(mp.x / 0.95f, fmaxf(mp.y - 0.5f, 0.0f) / 1.0f) - 1.0f, -mp.y - 0.2f);
        mouth = fmaxf(mouth, -p.z - 3.5f);
        mouth += 0.08f * (vnoise(mul(p, 3.0f)) - 0.5f);
        cliff = fmaxf(cliff, -mouth);
        U(&h, cliff * 0.7f, M_ROCK);
        for (int k = 0; k < 5; k++) {
            v3 rc = V(-2.4f + k * 1.25f + 0.3f * sinf(k * 5.0f), 0.0f, 1.3f + 0.9f * sinf(k * 2.1f));
            if (k == 2) continue;
            U(&h, (sdEll(sub(p, rc), V(0.32f, 0.22f, 0.28f)) - 0.04f * vnoise(mul(p, 8.0f))) * 0.8f, M_ROCK);
        }
        float grow = SP[1];
        if (grow > 0.01f) {
            for (int k = 0; k < 7; k++) {
                v3 pc = V(-2.0f + k * 0.68f, 0.0f, 0.35f + 0.45f * cosf(k * 1.7f));
                if (fabsf(pc.x) < 0.9f) pc.x += pc.x < 0 ? -0.9f : 0.9f;
                float bush = sdEll(sub(p, pc), V(0.25f * grow + 0.01f, 0.32f * grow + 0.01f, 0.25f * grow + 0.01f));
                if (bush < 0.1f) bush -= 0.08f * grow * fbm(mul(p, 9.0f));
                U(&h, bush * 0.7f, M_PLANT);
            }
            // vines hanging over the cave mouth
            float vine = fmaxf(fabsf(p.z - (-0.25f)) - 0.08f, fmaxf(fabsf(p.x) - 1.1f, fabsf(p.y - (1.75f - 0.6f * grow * (0.5f + 0.5f * vnoise(V(p.x * 6.0f, 0, 0))))) - 0.6f * grow));
            vine = fmaxf(vine, -(p.y - (1.25f - 0.5f * grow)));
            if (vine < 0.1f) vine -= 0.05f * vnoise(mul(p, 14.0f));
            U(&h, vine * 0.7f, M_PLANT);
        }
        break; }
    case 5: { // Caucasus summit: rock wall behind, iron rings, ground stake
        float ground = p.y - terrainH(p.x, p.z);
        U(&h, ground * 0.7f, M_ROCK);
        v3 w = sub(p, V(0, 0, -2.0f));
        float wall = w.z - 0.35f * fabsf(w.x) * 0.3f + 0.25f * (fbm(mul(p, 0.9f)) - 0.5f) + 0.06f * (vnoise(mul(p, 4.0f)) - 0.5f);
        wall = fmaxf(wall, p.y - (3.6f + 0.6f * fbm(V(p.x * 0.6f, 0.0f, 0.0f)) - 0.25f * p.x * p.x * 0.1f));
        U(&h, wall * 0.7f, M_ROCK);
        for (int s2 = -1; s2 <= 1; s2 += 2) {
            v3 rc = sub(p, V(1.15f * s2, 2.35f, -1.62f));
            U(&h, sdCap(rc, V(0, 0, -0.2f), V(0, 0, 0.02f), 0.045f), M_IRON);
            U(&h, sdTorus(rotX(sub(rc, V(0, -0.09f, 0.06f)), 1.5708f), 0.075f, 0.022f), M_IRON);
        }
        // ground stake in the foreground
        v3 sk = sub(p, V(0.75f, 0, 1.35f));
        U(&h, sdCap(sk, V(0, -0.2f, 0), V(0.02f, 0.28f, 0), 0.04f), M_IRON);
        U(&h, sdTorus(rotX(sub(sk, V(0.02f, 0.24f, 0)), 1.5708f), 0.06f, 0.018f), M_IRON);
        break; }
    case 6: { // Himalaya ridge
        float ground = p.y - terrainH(p.x, p.z);
        U(&h, ground * 0.7f, M_SNOW);
        // rock outcrops
        for (int k = 0; k < 4; k++) {
            v3 rc = V((k & 1 ? 1.6f : -1.7f), terrainH((k & 1 ? 1.6f : -1.7f), -k * 3.0f), -k * 3.0f + 1.0f);
            U(&h, (sdEll(sub(p, rc), V(0.5f, 0.6f, 0.45f)) + 0.12f * (fbm(mul(p, 3.0f)) - 0.5f)) * 0.8f, M_ROCK);
        }
        break; }
    case 7: { // heaven gate on clouds
        float cl = p.y + 0.05f - 0.25f * fbm(V(p.x * 0.5f, gtime * 0.05f, p.z * 0.5f)) - 0.1f * vnoise(mul(p, 2.0f));
        U(&h, cl * 0.6f, M_CLOUD);
        // gate: two tall pillars + arch, golden
        for (int s = -1; s <= 1; s += 2) {
            v3 c = sub(p, V(2.2f * s, 0, -4.0f));
            float dp = sdBox(sub(c, V(0, 3.0f, 0)), V(0.45f, 3.0f, 0.45f), 0.05f);
            dp -= 0.03f * fabsf(sinf(c.y * 6.0f));
            dp = fminf(dp, sdRoundCone(c, V(0, 6.0f, 0), V(0, 7.3f, 0), 0.5f, 0.05f));
            U(&h, dp, M_GOLD);
        }
        v3 a = sub(p, V(0, 5.8f, -4.0f));
        float arch = fmaxf(fabsf(len2(a.x, a.y) - 2.2f) - 0.22f, fabsf(a.z) - 0.3f); arch = fmaxf(arch, -a.y);
        U(&h, arch, M_GOLD);
        // gate doors (open by SP[2])
        float open = SP[2];
        for (int s = -1; s <= 1; s += 2) {
            v3 g = sub(p, V(1.75f * s, 2.9f, -4.0f));
            g = rotY(g, s * open * 1.3f);
            g = sub(g, V(-0.88f * s, 0, 0));
            float dg = sdBox(g, V(0.85f, 2.9f, 0.05f), 0.02f);
            float bars = fabsf(fmodf(fabsf(g.x) + 0.1f, 0.22f) - 0.11f) - 0.02f;
            dg = fmaxf(dg, -fmaxf(-bars, fabsf(g.y) - 2.6f) + 0.0f);
            U(&h, dg, M_GOLD);
        }
        break; }
    case 8: { // forge (blacksmith)
        U(&h, p.y, M_DIRT);
        float back = stoneWall(p, p.z + 2.0f); U(&h, back, M_STONE);
        U(&h, sdBox(sub(p, V(-1.6f, 0.5f, -1.4f)), V(0.7f, 0.5f, 0.5f), 0.05f), M_STONE); // hearth
        break; }
    case 9: { // tomb
        U(&h, p.y, M_STONE);
        U(&h, stoneWall(p, p.z + 2.0f), M_STONE);
        U(&h, sdBox(sub(p, V(0, 0.35f, 0)), V(0.7f, 0.35f, 1.2f), 0.03f), M_STONE); // slab
        break; }
    }
    return h;
}

// ---------------------------- lighting per scene ----------------------------------
typedef struct { v3 pos, col; float rad; int shadow; } plight;
typedef struct { v3 sunDir, sunCol, skyCol, gndCol, fogCol; float fogD; plight pl[4]; int npl; float exposure; } lighting;
static lighting LT;
// HQ: high quality look: directional key, cool fill, rim, surface detail (set by the environment variable HQ)

static void setupLighting(void) {
    memset(&LT, 0, sizeof LT); LT.exposure = 1.0f;
    switch (scene) {
    case 1: // night chamber: moon through window + torch
        LT.sunDir = norm(V(-0.85f, 0.55f, 0.2f)); LT.sunCol = mul(V(0.55f, 0.7f, 1.1f), 2.4f);
        LT.skyCol = V(0.09f, 0.1f, 0.15f); LT.gndCol = V(0.07f, 0.05f, 0.04f); LT.fogCol = V(0.03f, 0.035f, 0.05f); LT.fogD = 0.02f;
        LT.pl[0] = (plight){V(2.75f, 2.35f, -2.25f), mul(V(1.0f, 0.55f, 0.2f), 9.0f * (0.9f + 0.1f * sinf(gtime * 13.0f) * sinf(gtime * 7.1f))), 0.12f, 1};
        LT.pl[1] = (plight){V(0.5f, 2.6f, 2.0f), mul(V(0.45f, 0.55f, 0.85f), 1.6f), 0.0f, 0};
        LT.npl = 2; LT.exposure = 1.25f; break;
    case 2: // golden dusk
        LT.sunDir = norm(V(0.75f, 0.28f, 0.6f)); LT.sunCol = mul(V(1.0f, 0.62f, 0.32f), 2.6f);
        LT.skyCol = V(0.25f, 0.2f, 0.25f); LT.gndCol = V(0.12f, 0.07f, 0.04f); LT.fogCol = V(0.55f, 0.38f, 0.28f); LT.fogD = 0.012f; break;
    case 3: // underworld: teal river glow, cold
        LT.sunDir = norm(V(0.2f, 0.9f, -0.3f)); LT.sunCol = mul(V(0.25f, 0.4f, 0.5f), 0.35f);
        LT.skyCol = V(0.02f, 0.035f, 0.05f); LT.gndCol = V(0.0f, 0.06f, 0.07f); LT.fogCol = V(0.03f, 0.08f, 0.1f); LT.fogD = 0.06f;
        LT.pl[0] = (plight){V(0, 0.3f, 1.5f), V(0.2f, 1.2f, 1.1f), 0.5f, 0};
        LT.pl[1] = (plight){V(0.0f, 2.5f, 0.5f), mul(V(0.6f, 0.85f, 1.0f), SP[3]), 0.3f, 0}; // soul glow
        LT.npl = 2; break;
    case 4: { // cave: time of day SP[0] (0 night .. 0.5 noon .. 1 night)
        float tod = SP[0];
        float ang = tod * 6.2831853f;
        float sy = -cosf(ang);
        v3 sun = norm(V(sinf(ang) * 0.9f, sy, 0.45f));
        float day = sstep(-0.15f, 0.25f, sy);
        if (sy > -0.1f) { LT.sunDir = sun; LT.sunCol = mul(mixv(V(1.0f, 0.5f, 0.25f), V(1.0f, 0.93f, 0.85f), sstep(0.0f, 0.5f, sy)), 2.6f * day); }
        else { LT.sunDir = norm(V(-sinf(ang) * 0.9f, -sy, 0.45f)); LT.sunCol = mul(V(0.55f, 0.65f, 0.95f), 0.9f); }
        LT.skyCol = mixv(V(0.04f, 0.05f, 0.09f), V(0.35f, 0.45f, 0.65f), day);
        LT.gndCol = mixv(V(0.02f, 0.02f, 0.025f), V(0.25f, 0.2f, 0.14f), day);
        LT.fogCol = mixv(V(0.03f, 0.04f, 0.07f), V(0.6f, 0.65f, 0.75f), day); LT.fogD = 0.01f;
        LT.pl[0] = (plight){V(0, 0.7f, -1.8f), mul(V(1.0f, 0.65f, 0.3f), 1.1f), 0.4f, 0}; // faint warm glow from inside cave
        LT.npl = 1; break; }
    case 5: // stormy peak, dramatic
        LT.sunDir = norm(V(-0.5f, 0.75f, 0.45f)); LT.sunCol = mul(V(1.0f, 0.78f, 0.55f), 2.2f);
        LT.skyCol = V(0.42f, 0.44f, 0.52f); LT.gndCol = V(0.2f, 0.18f, 0.17f); LT.fogCol = V(0.38f, 0.4f, 0.48f); LT.fogD = 0.02f;
        LT.pl[0] = (plight){V(SP[5], 0.25f, SP[6]), mul(V(1.0f, 0.5f, 0.15f), SP[4] * 3.0f), 0.15f, 0}; // chain renewal glow
        LT.npl = 1; break;
    case 6: // Himalaya dawn
        LT.sunDir = norm(V(0.7f, 0.25f, -0.65f)); LT.sunCol = mul(V(1.0f, 0.7f, 0.45f), 2.8f);
        LT.skyCol = V(0.35f, 0.42f, 0.6f); LT.gndCol = V(0.4f, 0.4f, 0.45f); LT.fogCol = V(0.75f, 0.7f, 0.75f); LT.fogD = 0.015f; break;
    case 7: // heaven: bright warm
        LT.sunDir = norm(V(0.0f, 0.6f, -0.8f)); LT.sunCol = mul(V(1.0f, 0.88f, 0.65f), 2.6f);
        LT.skyCol = V(0.65f, 0.6f, 0.55f); LT.gndCol = V(0.7f, 0.62f, 0.5f); LT.fogCol = V(1.0f, 0.9f, 0.75f); LT.fogD = 0.02f;
        LT.pl[0] = (plight){V(SP[4], 0.6f, SP[6]), mul(V(1.0f, 0.9f, 0.6f), SP[3] * 6.0f), 0.2f, 0}; // dharma light
        LT.npl = 1; LT.exposure = 0.5f; break;
    case 8: // forge
        LT.sunDir = norm(V(0.3f, 0.8f, 0.5f)); LT.sunCol = V(0.15f, 0.15f, 0.2f);
        LT.skyCol = V(0.03f, 0.03f, 0.04f); LT.gndCol = V(0.03f, 0.02f, 0.01f); LT.fogCol = V(0.05f, 0.03f, 0.02f); LT.fogD = 0.03f;
        LT.pl[0] = (plight){V(-1.5f, 1.2f, -1.0f), mul(V(1.0f, 0.45f, 0.12f), 12.0f), 0.2f, 1};
        LT.pl[2] = (plight){V(1.5f, 2.0f, 2.0f), mul(V(0.4f, 0.5f, 0.7f), 1.5f), 0.0f, 0};
        LT.pl[1] = (plight){V(0.3f, 0.9f, 0.3f), mul(V(1.0f, 0.7f, 0.3f), SP[4] * 8.0f), 0.05f, 0};
        LT.npl = 3; break;
    case 9: // tomb, candles
        LT.sunDir = norm(V(0.3f, 0.8f, 0.5f)); LT.sunCol = V(0.05f, 0.05f, 0.07f);
        LT.skyCol = V(0.02f, 0.02f, 0.025f); LT.gndCol = V(0.02f, 0.015f, 0.01f); LT.fogCol = V(0.02f, 0.015f, 0.01f); LT.fogD = 0.04f;
        LT.pl[0] = (plight){V(-0.9f, 0.9f, 0.6f), mul(V(1.0f, 0.6f, 0.25f), 2.5f), 0.05f, 1};
        LT.pl[1] = (plight){V(0.9f, 0.9f, -0.6f), mul(V(1.0f, 0.6f, 0.25f), 2.5f), 0.05f, 0};
        LT.npl = 2; break;
    case 11: LT.sunDir = norm(V(SP[0], SP[1], SP[2])); LT.sunCol = mul(V(1.0f, 0.62f, 0.32f), 2.2f);
        LT.skyCol = V(0.3f, 0.15f, 0.45f); LT.gndCol = V(0.25f, 0.12f, 0.1f); LT.fogCol = V(0.6f, 0.25f, 0.35f); LT.fogD = 0.003f;
        LT.pl[0] = (plight){V(SP[0], SP[1], SP[2]), V(0, 0, 0), 0, 0}; LT.npl = 0; break;
    case 12: LT.sunDir = norm(V(SP[0], SP[1], SP[2])); LT.sunCol = mul(V(1.0f, 0.8f, 0.5f), 2.1f);
        LT.skyCol = V(0.45f, 0.6f, 0.9f); LT.gndCol = V(0.35f, 0.4f, 0.15f); LT.fogCol = V(1.0f, 0.78f, 0.55f); LT.fogD = 0.02f;
        LT.pl[0] = (plight){V(SP[0], SP[1], SP[2]), V(0, 0, 0), 0, 0}; LT.npl = 0; break;
    case 13: LT.sunDir = norm(V(0.5f, 0.6f, -0.6f)); LT.sunCol = mul(V(0.6f, 0.75f, 1.0f), 1.1f * (0.25f + 0.75f * SP[0]));
        if (SP[1] > 0) { LT.sunDir = norm(V(-0.6f, 0.25f, -0.8f)); LT.sunCol = mul(V(1.0f, 0.55f, 0.3f), 1.8f); }
        LT.skyCol = V(0.1f, 0.13f, 0.35f); LT.gndCol = V(0.05f, 0.04f, 0.08f); LT.fogCol = V(0.02f, 0.035f, 0.1f); LT.fogD = 0.01f;
        LT.pl[0] = (plight){V(-4.0f, 1.3f, 0.5f), mul(V(1.0f, 0.6f, 0.25f), 3.0f), 0.3f, 0};
        LT.pl[1] = (plight){V(-5.5f, 1.3f, -2.5f), mul(V(1.0f, 0.6f, 0.25f), 3.0f), 0.3f, 0}; LT.npl = 2; LT.exposure = 1.0f; break;
    case 20: LT.sunDir = norm(V(0.45f, 0.55f, 0.7f)); LT.sunCol = mul(V(0.65f, 0.8f, 1.0f), 1.5f);
        LT.skyCol = V(0.15f, 0.3f, 0.45f); LT.gndCol = V(0.2f, 0.25f, 0.35f); LT.fogCol = V(0.04f, 0.1f, 0.2f); LT.fogD = 0.012f;
        LT.pl[0] = (plight){V(2.2f, 2.8f, 1.2f), mul(V(1.0f, 0.8f, 0.3f), 2.5f * SP[0]), 0.3f, 0}; LT.npl = 1; LT.exposure = 1.0f; break;
    case 14: LT.sunDir = norm(V(0.2f, 0.8f, 0.6f)); LT.sunCol = mul(V(1.0f, 0.85f, 0.55f), 2.0f);
        LT.skyCol = V(0.2f, 0.25f, 0.6f); LT.gndCol = V(0.1f, 0.35f, 0.6f); LT.fogCol = V(0.02f, 0.03f, 0.1f); LT.fogD = 0.004f;
        LT.pl[0] = (plight){V(0, 2.5f, 1.0f), mul(V(1.0f, 0.8f, 0.4f), 1.5f * (1.0f + 1.2f * SP[1])), 0.4f, 0}; LT.npl = 1; break;
    case 15: LT.sunDir = norm(V(0.4f, 0.6f, 0.7f)); LT.sunCol = V(1.6f, 1.5f, 1.4f);
        LT.skyCol = V(0.3f, 0.28f, 0.45f); LT.gndCol = V(0.05f, 0.04f, 0.08f); LT.fogCol = V(0.06f, 0.03f, 0.12f); LT.fogD = 0.002f; break;
    case 17: LT.sunDir = norm(V(SP[0], SP[1], SP[2])); LT.sunCol = mul(V(1.0f, 0.65f, 0.35f), 2.2f);
        LT.skyCol = V(0.5f, 0.35f, 0.5f); LT.gndCol = V(0.45f, 0.3f, 0.15f); LT.fogCol = V(0.95f, 0.6f, 0.45f); LT.fogD = 0.008f;
        LT.pl[0] = (plight){V(SP[0], SP[1], SP[2]), V(0, 0, 0), 0, 0}; LT.npl = 0; break;
    case 18: LT.sunDir = norm(V(SP[0], SP[1], SP[2])); LT.sunCol = mul(V(1.0f, 0.92f, 0.8f), 2.0f);
        LT.skyCol = V(0.4f, 0.55f, 0.9f); LT.gndCol = V(0.25f, 0.4f, 0.15f); LT.fogCol = V(0.7f, 0.82f, 0.95f); LT.fogD = 0.012f; if (HQ) { LT.fogCol = V(0.26f, 0.46f, 0.72f); LT.fogD = 0.016f; }
        LT.pl[0] = (plight){V(SP[0], SP[1], SP[2]), V(0, 0, 0), 0, 0}; LT.npl = 0; break;
    case 19: LT.sunDir = norm(V(SP[0], SP[1], SP[2])); LT.sunCol = mul(V(1.0f, 0.55f, 0.3f), 1.9f);
        LT.skyCol = V(0.4f, 0.25f, 0.55f); LT.gndCol = V(0.35f, 0.25f, 0.2f); LT.fogCol = V(0.6f, 0.35f, 0.45f); LT.fogD = 0.006f;
        LT.pl[0] = (plight){V(SP[0], SP[1], SP[2]), V(0, 0, 0), 0, 0};
        LT.pl[1] = (plight){V(0, 1.4f, -2.0f), mul(V(1.0f, 0.6f, 0.25f), 2.5f * (1.0f + SP[5])), 0.3f, 0}; LT.npl = 2; break;
    case 10: // bright cartoon day above clouds; SP[0..2] sun position
        LT.sunDir = norm(V(SP[0], SP[1], SP[2])); LT.sunCol = mul(V(1.0f, 0.9f, 0.75f), 1.9f);
        LT.skyCol = V(0.25f, 0.45f, 0.95f); LT.gndCol = V(0.7f, 0.72f, 0.8f); LT.fogCol = V(0.5f, 0.78f, 1.0f); LT.fogD = 0.0025f;
        LT.pl[0] = (plight){V(SP[0], SP[1], SP[2]), V(0, 0, 0), 0.0f, 0};
        LT.npl = 1; LT.exposure = 1.0f;
        if (SP[5] > 0) { float k = SP[5]; LT.sunCol = mixv(LT.sunCol, V(0.45f, 0.55f, 1.05f), k); LT.skyCol = mixv(LT.skyCol, V(0.10f, 0.13f, 0.42f), k); LT.gndCol = mixv(LT.gndCol, V(0.12f, 0.13f, 0.35f), k); LT.fogCol = mixv(LT.fogCol, V(0.10f, 0.12f, 0.40f), k); }
        if (SP[4] > 0) { float k = SP[4]; LT.sunCol = mixv(LT.sunCol, mul(V(1.0f, 0.35f, 0.15f), 1.6f), k); LT.skyCol = mixv(LT.skyCol, V(0.5f, 0.12f, 0.1f), k); LT.gndCol = mixv(LT.gndCol, V(0.45f, 0.2f, 0.2f), k); LT.fogCol = mixv(LT.fogCol, V(0.6f, 0.15f, 0.1f), k); }
        break;
    default:
        LT.sunDir = norm(V(-0.5f, 0.6f, 0.6f)); LT.sunCol = V(1.7f, 1.55f, 1.4f);
        LT.skyCol = V(0.3f, 0.36f, 0.48f); LT.gndCol = V(0.12f, 0.1f, 0.08f); LT.fogCol = V(0.5f, 0.55f, 0.65f); LT.fogD = 0.01f;
    }
}

// ---------------------------- sky / background -----------------------------------
static v3 starField(v3 d, float amt) {
    v3 q = mul(d, 140.0f);
    float fx = floorf(q.x), fy = floorf(q.y), fz = floorf(q.z);
    float s = hash3((int)fx, (int)fy, (int)fz);
    if (s < 0.975f) return V(0, 0, 0);
    v3 cc = V(fx + 0.3f + 0.4f * hash3((int)fx, (int)fy, (int)fz + 7), fy + 0.3f + 0.4f * hash3((int)fx + 3, (int)fy, (int)fz), fz + 0.3f + 0.4f * hash3((int)fx, (int)fy + 5, (int)fz));
    v3 dd = sub(q, cc); dd = sub(dd, mul(d, dot(dd, d)));
    float r = len(dd), sz = 0.12f + 0.16f * (s - 0.975f) / 0.025f;
    float tw = 0.7f + 0.3f * sinf(gtime * 3.0f + s * 40.0f);
    float st = sstep(sz, sz * 0.25f, r) * tw * amt * 4.0f;
    return V(st, st, st * 1.1f);
}
static float mountainRidge(float az, float seed, float amp) { // silhouette height by azimuth
    return amp * (0.55f * fbm2(az * 2.2f + seed, seed) + 0.45f * fabsf(n2(az * 6.0f + seed * 3.0f, seed + 1.0f) - 0.5f) * 1.6f);
}
static v3 sky(v3 d, v3 *glow) {
    *glow = V(0, 0, 0);
    v3 c;
    float az = atan2f(d.x, -d.z), el = d.y;
    switch (scene) {
    case 1: case 8: case 9: { c = mul(LT.skyCol, 0.5f); break; }
    case 2: { // sunset over the sea
        c = mixv(V(1.0f, 0.55f, 0.3f), V(0.25f, 0.28f, 0.5f), sstep(-0.05f, 0.5f, el));
        float sd = fmaxf(dot(d, LT.sunDir), 0);
        c = add(c, mul(V(1.0f, 0.65f, 0.35f), powf(sd, 12.0f) * 1.2f + powf(sd, 400.0f) * 6.0f));
        *glow = mul(V(1.0f, 0.6f, 0.3f), powf(sd, 30.0f) * 0.8f);
        float cl = sstep(0.5f, 0.8f, fbm(V(d.x * 3.0f / (el + 0.2f), 1.0f, d.z * 3.0f / (el + 0.2f))));
        c = mixv(c, V(1.0f, 0.55f, 0.45f), cl * 0.5f * sstep(0.0f, 0.15f, el));
        if (el < 0.02f) c = mixv(c, V(0.2f, 0.22f, 0.32f), 0.6f);
        break; }
    case 3: c = V(0.0f, 0.01f, 0.015f); break;
    case 4: {
        float tod = SP[0], ang = tod * 6.2831853f, sy = -cosf(ang);
        float day = sstep(-0.15f, 0.25f, sy);
        v3 night = mixv(V(0.02f, 0.03f, 0.06f), V(0.005f, 0.008f, 0.02f), sstep(0, 0.6f, el));
        v3 dayc = mixv(V(0.75f, 0.72f, 0.7f), V(0.3f, 0.5f, 0.85f), sstep(0.0f, 0.6f, el));
        float dusk = sstep(-0.25f, 0.0f, sy) * (1.0f - sstep(0.0f, 0.3f, sy));
        c = mixv(night, dayc, day);
        c = add(c, mul(V(0.9f, 0.4f, 0.2f), dusk * sstep(0.4f, 0.0f, el) * 0.8f));
        c = add(c, starField(d, 1.0f - day));
        // milky glow band
        c = add(c, mul(V(0.06f, 0.06f, 0.09f), (1 - day) * expf(-powf((d.x * 0.6f + d.y * 0.8f - 0.3f) * 4.0f, 2))));
        v3 sun = norm(V(sinf(ang) * 0.9f, sy, 0.45f));
        float sd = fmaxf(dot(d, sun), 0);
        c = add(c, mul(V(1.0f, 0.9f, 0.7f), powf(sd, 600.0f) * 30.0f * day + powf(sd, 8.0f) * 0.3f * day));
        v3 moon = norm(V(-sinf(ang) * 0.9f, -sy, 0.45f));
        float md = fmaxf(dot(d, moon), 0);
        c = add(c, mul(V(0.9f, 0.95f, 1.0f), sstep(0.9994f, 0.9996f, md) * 3.0f * (1 - day) + powf(md, 50.0f) * 0.15f * (1 - day)));
        *glow = mul(V(1.0f, 0.9f, 0.7f), powf(sd, 60.0f) * day);
        // distant hills
        float rh = mountainRidge(az, 4.0f, 0.12f) - 0.02f;
        if (el < rh) c = mixv(mixv(V(0.01f, 0.012f, 0.02f), V(0.35f, 0.38f, 0.45f), day), c, 0.25f);
        break; }
    case 5: { // stormy dramatic with sea of clouds below
        c = mixv(V(0.75f, 0.62f, 0.5f), V(0.18f, 0.22f, 0.32f), sstep(-0.1f, 0.6f, el));
        float sd = fmaxf(dot(d, LT.sunDir), 0);
        c = add(c, mul(V(1.0f, 0.75f, 0.45f), powf(sd, 16.0f) * 1.0f));
        float cl = fbm(V(d.x * 2.5f / (fabsf(el) + 0.15f) + gtime * 0.02f, 3.0f, d.z * 2.5f / (fabsf(el) + 0.15f)));
        c = mixv(c, mixv(V(0.15f, 0.16f, 0.2f), V(0.6f, 0.55f, 0.52f), sd), sstep(0.45f, 0.7f, cl) * 0.7f * sstep(0.0f, 0.1f, el));
        float rh = mountainRidge(az, 1.0f, 0.22f) - 0.06f;
        if (el < rh) { float t = sstep(rh - 0.15f, rh, el); c = mixv(mixv(V(0.12f, 0.12f, 0.15f), V(0.85f, 0.85f, 0.9f), t), c, 0.35f); }
        if (el < -0.05f) { float cb = fbm(V(d.x * 4.0f / (-el), 1.0f, d.z * 4.0f / (-el))); c = mixv(V(0.55f, 0.55f, 0.6f), V(0.85f, 0.82f, 0.8f), cb); }
        *glow = mul(V(1.0f, 0.7f, 0.4f), powf(sd, 40.0f) * 0.5f);
        break; }
    case 6: { // dawn snowy peaks
        c = mixv(V(1.0f, 0.72f, 0.55f), V(0.32f, 0.45f, 0.75f), sstep(-0.05f, 0.55f, el));
        float sd = fmaxf(dot(d, LT.sunDir), 0);
        c = add(c, mul(V(1.0f, 0.8f, 0.55f), powf(sd, 10.0f) * 0.9f + powf(sd, 500.0f) * 10.0f));
        *glow = mul(V(1.0f, 0.75f, 0.5f), powf(sd, 25.0f) * 0.8f);
        float rh = mountainRidge(az, 7.0f, 0.38f) - 0.04f;
        if (el < rh) {
            float t = sstep(rh - 0.12f, rh, el);
            v3 lit = mixv(V(0.55f, 0.58f, 0.7f), V(1.0f, 0.88f, 0.8f), sstep(0.0f, 1.0f, sinf(az * 3.0f) * 0.5f + 0.5f));
            c = mixv(mixv(V(0.35f, 0.4f, 0.55f), lit, t), c, 0.25f);
        }
        float rh2 = mountainRidge(az + 1.3f, 2.0f, 0.18f) - 0.06f;
        if (el < rh2) c = mixv(V(0.45f, 0.48f, 0.6f), c, 0.3f);
        break; }
    case 7: { // golden heavenly sky
        c = mixv(V(1.0f, 0.85f, 0.6f), V(0.55f, 0.6f, 0.85f), sstep(0.0f, 0.8f, el));
        float sd = fmaxf(dot(d, LT.sunDir), 0);
        c = add(c, mul(V(1.0f, 0.9f, 0.7f), powf(sd, 6.0f) * 1.2f));
        float cl = fbm(V(d.x * 2.0f / (el + 0.3f), 2.0f + gtime * 0.01f, d.z * 2.0f / (el + 0.3f)));
        c = mixv(c, V(1.0f, 0.95f, 0.88f), sstep(0.5f, 0.75f, cl) * 0.6f);
        // rays
        float ray = powf(0.5f + 0.5f * sinf(az * 40.0f), 8.0f) * sd * 0.4f;
        c = add(c, V(ray, ray * 0.9f, ray * 0.7f));
        *glow = mul(V(1.0f, 0.85f, 0.6f), powf(sd, 8.0f) * 0.5f);
        break; }
    case 10: case 11: case 12: case 17: case 18: case 19: {
        float doom = scene == 10 ? SP[4] : 0.0f;
        if (scene == 10) c = mixv(mixv(V(0.5f, 0.78f, 1.0f), V(0.01f, 0.12f, 0.6f), sstep(-0.05f, 0.7f, el)), mixv(V(1.0f, 0.35f, 0.08f), V(0.15f, 0.02f, 0.05f), sstep(-0.05f, 0.6f, el)), doom);
        if (scene == 10 && SP[5] > 0) { c = mixv(c, mixv(V(0.16f, 0.14f, 0.55f), V(0.02f, 0.02f, 0.2f), sstep(-0.05f, 0.6f, el)), SP[5]); c = add(c, starField(d, 2.2f * SP[5])); }
        if (scene == 10) {}
        else if (scene == 11) c = mixv(mixv(V(1.0f, 0.45f, 0.1f), V(0.7f, 0.15f, 0.3f), sstep(-0.05f, 0.18f, el)), V(0.08f, 0.02f, 0.2f), sstep(0.12f, 0.5f, el));
        else if (scene == 12) c = mixv(mixv(V(1.0f, 0.72f, 0.35f), V(0.95f, 0.85f, 0.7f), sstep(-0.05f, 0.2f, el)), V(0.25f, 0.55f, 0.95f), sstep(0.15f, 0.7f, el));
        else if (scene == 17) c = mixv(mixv(V(1.0f, 0.55f, 0.15f), V(0.95f, 0.4f, 0.3f), sstep(-0.05f, 0.18f, el)), V(0.2f, 0.08f, 0.35f), sstep(0.15f, 0.6f, el));
        else if (scene == 18 && HQ) c = mixv(mixv(V(0.62f, 0.78f, 0.88f), V(0.26f, 0.56f, 0.92f), sstep(-0.05f, 0.22f, el)), V(0.03f, 0.17f, 0.55f), sstep(0.15f, 0.75f, el));
        else if (scene == 18) c = mixv(mixv(V(0.85f, 0.92f, 1.0f), V(0.55f, 0.78f, 1.0f), sstep(-0.05f, 0.2f, el)), V(0.1f, 0.35f, 0.85f), sstep(0.15f, 0.7f, el));
        else c = mixv(mixv(V(1.0f, 0.5f, 0.2f), V(0.85f, 0.3f, 0.45f), sstep(-0.05f, 0.18f, el)), V(0.12f, 0.06f, 0.3f), sstep(0.12f, 0.55f, el));
        if (el > 0.02f) { float cl = fbm(V(d.x * 1.8f / (el + 0.25f), 4.0f, d.z * 1.8f / (el + 0.25f) + gtime * 0.01f));
            float m = sstep(0.55f, 0.6f, cl) * sstep(0.02f, 0.12f, el) * (1.0f - sstep(0.4f, 0.7f, el));
            v3 cc = (scene == 11 || scene == 19 || scene == 17) ? V(1.0f, 0.62f, 0.55f) : (scene == 12 || scene == 18 ? V(1.0f, 1.0f, 1.0f) : mixv(V(1.0f, 1.0f, 1.0f), V(0.5f, 0.15f, 0.12f), doom));
            if (scene == 10 && SP[5] > 0) cc = mixv(cc, V(0.22f, 0.24f, 0.6f), SP[5]);
            c = mixv(c, cc, m * 0.85f); }
        if (scene == 11 || scene == 12 || scene == 17 || scene == 18 || scene == 19) {
            float r1 = mountainRidge(az, scene == 11 ? 3.0f : 5.0f, 0.2f) - 0.05f, r2 = mountainRidge(az + 2.0f, 8.0f, 0.12f) - 0.06f;
            v3 m1 = (scene == 11 || scene == 19 || scene == 17) ? V(0.55f, 0.25f, 0.5f) : V(0.45f, 0.6f, 0.8f), m2 = (scene == 11 || scene == 19 || scene == 17) ? V(0.4f, 0.15f, 0.4f) : (scene == 18 ? V(0.25f, 0.55f, 0.3f) : V(0.3f, 0.5f, 0.45f));
            if (scene == 17) { m1 = V(0.85f, 0.5f, 0.35f); m2 = V(0.75f, 0.45f, 0.3f); }
            if (el < r1) c = mixv(c, m1, 0.85f);
            if (el < r2) c = mixv(c, m2, 0.9f);
        }
        v3 sd3 = norm(LT.pl[0].pos); float cs = dot(d, sd3);
        float ang = acosf(clampf(cs, -1, 1)), R = SP[3];
        if (R > 0.001f) {
            v3 ax = norm(cross(sd3, V(0, 1, 0))), ay = cross(ax, sd3);
            float pa = atan2f(dot(d, ay), dot(d, ax));
            float wob = 1.0f + 0.035f * sinf(pa * 12.0f + gtime * 2.0f) + 0.02f * sinf(pa * 19.0f - gtime * 3.0f);
            float rays = powf(0.5f + 0.5f * sinf(pa * 14.0f + gtime * 0.4f), 8.0f);
            float Rw = R * wob; float oa = fmaxf(ang - Rw, 0.0f);
            v3 hal = scene == 11 ? V(1.0f, 0.45f, 0.2f) : V(1.0f, 0.6f, 0.15f);
            c = add(c, mul(hal, expf(-oa * 6.0f / R) * 0.5f));
            c = add(c, mul(V(1.0f, 0.8f, 0.4f), rays * expf(-oa * 1.2f / R) * 0.35f * (scene == 11 ? 0.5f : 1.0f)));
            float disc = sstep(R * wob * 1.01f, R * wob * 0.99f, ang);
            float core = 1.0f - ang / (R * wob);
            v3 sc = mixv(V(1.0f, 0.38f, 0.0f), V(1.0f, 0.8f, 0.25f), sstep(0.0f, 0.8f, core));
            if (doom > 0) sc = mixv(sc, V(1.0f, 0.15f, 0.02f), doom * 0.7f);
            c = mixv(c, sc, disc);
            *glow = mul(V(1.0f, 0.55f, 0.1f), disc * 0.35f + expf(-oa * 3.0f / R) * 0.12f);
        }
        break; }
    case 13: {
        c = mixv(V(0.03f, 0.045f, 0.14f), V(0.0f, 0.004f, 0.025f), sstep(-0.05f, 0.45f, el));
        if (SP[1] > 0) { v3 tw = mixv(mixv(V(1.0f, 0.45f, 0.15f), V(0.7f, 0.25f, 0.45f), sstep(-0.02f, 0.15f, el)), V(0.08f, 0.06f, 0.3f), sstep(0.12f, 0.5f, el));
            float sd = fmaxf(dot(d, norm(V(-0.6f, 0.03f, -0.8f))), 0); tw = add(tw, mul(V(1.0f, 0.5f, 0.1f), powf(sd, 40.0f) * 1.5f + powf(sd, 6.0f) * 0.3f)); c = mixv(c, tw, SP[1]); }
        c = add(c, starField(d, 1.2f));
        c = add(c, mul(V(0.1f, 0.08f, 0.18f), expf(-powf((d.x * 0.5f + d.y * 0.9f - 0.45f) * 3.5f, 2))));
        break; }
    case 20: {
        c = mixv(V(0.04f, 0.12f, 0.25f), V(0.0f, 0.01f, 0.05f), sstep(-0.05f, 0.55f, el));
        c = add(c, starField(d, 1.3f));
        float band = expf(-powf((el - 0.32f - 0.08f * sinf(az * 3.0f + 1.0f)) * 9.0f, 2.0f));
        float cur = 0.5f + 0.5f * sinf(az * 23.0f + 2.0f * sinf(az * 5.0f));
        c = add(c, mul(V(0.1f, 0.9f, 0.55f), band * (0.35f + 0.35f * cur)));
        c = add(c, mul(V(0.45f, 0.2f, 0.8f), expf(-powf((el - 0.45f) * 7.0f, 2.0f)) * 0.18f * cur));
        *glow = mul(V(0.1f, 0.8f, 0.5f), band * 0.12f);
        break; }
    case 14: {
        c = mixv(V(0.04f, 0.02f, 0.1f), V(0.0f, 0.0f, 0.015f), sstep(-0.1f, 0.5f, el));
        float n1 = fbm(mul(d, 2.5f)), n2 = fbm(add(mul(d, 4.0f), V(5, 1, 2)));
        c = add(c, mul(V(0.35f, 0.05f, 0.45f), sstep(0.5f, 0.8f, n1) * 0.45f));
        c = add(c, mul(V(0.02f, 0.25f, 0.4f), sstep(0.55f, 0.85f, n2) * 0.35f));
        c = add(c, starField(d, 1.6f));
        v3 gd[3] = { norm(V(-0.5f, 0.45f, -0.75f)), norm(V(0.6f, 0.3f, -0.75f)), norm(V(0.1f, 0.75f, -0.65f)) };
        for (int k = 0; k < 3; k++) {
            v3 ax = norm(cross(gd[k], V(0, 1, 0))), ay = cross(ax, gd[k]);
            float x = dot(d, ax), y = dot(d, ay), z = dot(d, gd[k]); if (z < 0.8f) continue;
            float sc2 = 9.0f - k * 2.0f; x *= sc2; y *= sc2 * 1.6f;
            float r = len2(x, y), a = atan2f(y, x);
            float arm = powf(0.5f + 0.5f * cosf(2.0f * a - 5.0f * logf(r + 0.05f) + gtime * 0.3f), 3.0f) * expf(-r * 2.2f);
            v3 gc = k == 0 ? V(1.0f, 0.75f, 0.5f) : (k == 1 ? V(0.6f, 0.75f, 1.0f) : V(1.0f, 0.6f, 0.9f));
            c = add(c, mul(gc, arm * 1.2f + expf(-r * 9.0f) * 1.5f));
        }
        *glow = mul(c, 0.1f);
        break; }
    case 15: {
        c = mixv(V(0.25f, 0.05f, 0.35f), V(0.015f, 0.01f, 0.06f), sstep(-0.05f, 0.5f, el));
        c = add(c, starField(d, 1.0f));
        break; }
    default: c = mixv(V(0.6f, 0.65f, 0.7f), V(0.3f, 0.45f, 0.7f), sstep(0, 0.6f, el));
    }
    return c;
}

// ---------------------------- shading -----------------------------------------------
static v3 calcNormal(v3 p, float e) {
    int w;
    v3 k1 = V(1, -1, -1), k2 = V(-1, -1, 1), k3 = V(-1, 1, -1), k4 = V(1, 1, 1);
    v3 n = add(add(mul(k1, mapScene(add(p, mul(k1, e)), &w).d), mul(k2, mapScene(add(p, mul(k2, e)), &w).d)),
               add(mul(k3, mapScene(add(p, mul(k3, e)), &w).d), mul(k4, mapScene(add(p, mul(k4, e)), &w).d)));
    return norm(n);
}
static float calcAO(v3 p, v3 n) {
    float occ = 0, sca = 1; int w;
    for (int i = 0; i < 5; i++) {
        float h = 0.02f + 0.07f * i;
        float d = mapScene(add(p, mul(n, h)), &w).d;
        occ += (h - d) * sca; sca *= 0.75f;
    }
    return clampf(1 - 1.8f * occ, 0.0f, 1);
}
static float objDist(v3 p, float *exact) {
    float best = 1e9f, ex = 1e9f;
    for (int i = 0; i < nobj; i++) {
        obj *o = &objs[i]; v3 lp = toLocal(o, p);
        float bl = len(sub(lp, o->bc)) - o->bound;
        if (bl > 0.1f) { best = fminf(best, bl * o->s); continue; }
        hit h = objSDF(o, lp); float d = h.d * o->s; best = fminf(best, d); if (h.m != M_NONE) ex = fminf(ex, d);
    }
    *exact = ex; return best;
}
static float softShadow(v3 ro, v3 rd, float tmax, float k) {
    float res = 1.0f, t = 0.03f, ph = 1e10f;
    gShadow = 1;
    for (int i = 0; i < 80; i++) {
        v3 p = add(ro, mul(rd, t));
        float ex; float ho = objDist(p, &ex);
        float he = envSDF(p).d;
        if (ex < 1e8f && t > 0.05f) {
            float y = ex * ex / (2.0f * ph); float dd = sqrtf(fmaxf(ex * ex - y * y, 0));
            res = fminf(res, k * dd / fmaxf(t - y, 1e-4f));
            ph = ex;
        } else ph = 1e10f;
        if (t > 0.15f) res = fminf(res, 30.0f * he / t);
        if ((he < 0.0015f && t > 0.15f) || (ex < 0.0008f && t > 0.08f)) { gShadow = 0; return 0.0f; }
        float h = fminf(he, ho);
        t += clampf(h, 0.01f, 0.25f);
        if (res < 0.005f || t > tmax) break;
    }
    gShadow = 0;
    res = clampf(res, 0, 1);
    return res * res * (3 - 2 * res);
}
static int curObj; // object index for shading
static void materialProps(int m, v3 p, v3 n, int which, v3 *alb, float *rough, float *metal, v3 *emis, float *sheen) {
    *rough = 0.6f; *metal = 0; *emis = V(0, 0, 0); *sheen = 0;
    switch (m) {
    case M_FUR: {
        const obj *o = &objs[which]; const dogStyle *s = &DS[(int)o->prm]; const dogRig *r = &o->rig;
        v3 lp = toLocal(o, p);
        v3 c = s->c1;
        v3 hp = headLocal(r, lp);
        float hL = s->headL, hW = s->headW;
        float onHead = sstep(hL + s->muzL + 0.06f, hL + s->muzL, len(hp)) * sstep(-0.02f, 0.03f, len(sub(lp, r->N0)) - len(sub(lp, r->Hc)) + 0.02f);
        float yb = r->chest.y, cbot = r->chestBot;
        float belly = sstep(yb - (yb - cbot) * 0.35f, cbot + 0.01f, lp.y) * sstep(0.02f, 0.06f, lp.y);
        float chestF = sstep(r->chest.z, r->chest.z + r->rc.z * 0.8f, lp.z) * sstep(yb + 0.03f, yb - 0.05f, lp.y);
        float socks = sstep(s->Hw * 0.28f, s->Hw * 0.16f, lp.y);
        float muz = onHead * sstep(hL * 0.32f, hL * 0.5f, hp.z) * sstep(hW * 0.05f, -hW * 0.25f, hp.y);
        float earZ = onHead * sstep(hW * 0.25f, hW * 0.45f, hp.y) * sstep(hW * 0.5f, hW * 0.7f, fabsf(hp.x)) * sstep(hL * 0.15f, 0.0f, hp.z);
        if (s->pattern == 1 || s->pattern == 5) {
            float blaze = onHead * sstep(hW * 0.16f, hW * 0.08f, fabsf(hp.x)) * sstep(hL * 0.05f, hL * 0.3f, hp.z) * sstep(-hW * 0.1f, hW * 0.2f, hp.y);
            float w = fmaxf(fmaxf(chestF, belly), fmaxf(socks, fmaxf(muz, blaze)));
            if (s->pattern == 5) w = fmaxf(chestF * 0.95f, fmaxf(socks * 0.8f, muz * 0.5f));
            c = mixv(c, s->c2, clampf(w, 0, 1));
            c = mixv(c, s->c3, sstep(r->top - 0.08f, r->top, lp.y) * (1 - w) * 0.7f);
        } else if (s->pattern == 2) {
            c = mixv(c, s->c3, earZ);
            c = mixv(c, s->c2, belly * 0.6f);
        } else if (s->pattern == 3) {
            c = mixv(c, s->c3, sstep(-0.03f, 0.05f, lp.y - (r->top - 0.06f)) * 0.85f);
            c = mixv(c, s->c2, fmaxf(belly, fmaxf(muz * 0.8f, chestF * 0.6f)));
        } else if (s->pattern == 4) {
            c = mixv(c, s->c3, onHead * sstep(hW * 0.2f, -hW * 0.25f, hp.y) * sstep(hW * 0.55f, hW * 0.7f, fabsf(hp.x)) * 0.8f);
            c = mixv(c, s->c2, fmaxf(belly, chestF) * 0.75f);
        } else if (s->pattern == 0 && s->coat == 2) {
            c = mixv(c, s->c3, fmaxf(earZ, muz * 0.5f));
        }
        float age = o->q[17];
        if (age > 0.01f) c = mixv(c, V(0.7f, 0.68f, 0.64f), age * fmaxf(muz, onHead * sstep(hL * 0.1f, hL * 0.4f, hp.z) * 0.6f));
        float bl = o->q[16];
        if (bl > 0.01f) c = mixv(c, V(0.2f, 0.025f, 0.02f), 0.8f * bl * onHead * sstep(hL * 0.35f, hL * 0.6f, hp.z) * sstep(0.0f, -hW * 0.45f, hp.y) * (0.6f + 0.4f * vnoise(mul(lp, 50.0f))));
        // hair strands in shading (flow mostly along body z, along legs y)
        float legness = sstep(cbot + 0.02f, cbot - 0.06f, lp.y);
        v3 fq = legness > 0.5f ? V(lp.x * 260.0f, lp.y * 40.0f, lp.z * 260.0f) : V(lp.x * 260.0f, lp.y * 200.0f, lp.z * 45.0f);
        if (onHead > 0.5f) fq = V(hp.x * 260.0f, hp.y * 200.0f, hp.z * 60.0f);
        float strand = s->coat == 0 ? 0.0f : vnoise(fq);
        float fv = s->coat == 0 ? 0.94f + 0.1f * vnoise(mul(lp, 30.0f)) : (0.82f + 0.3f * strand) * (0.9f + 0.2f * vnoise(mul(lp, 12.0f)));
        c = mul(c, fv);
        if ((int)o->prm == 5 && onHead > 0.5f) {
            float lip = sstep(hL * 0.45f, hL * 0.6f, hp.z) * sstep(-hW * 0.45f, -hW * 0.52f, hp.y) * sstep(-hW * 0.62f, -hW * 0.55f, hp.y) * sstep(s->muzR * 0.3f, s->muzR * 0.6f, fabsf(hp.x));
            if (lip > 0.1f) { c = mixv(c, V(1.0f, 0.65f, 0.15f), lip); *metal = lip; }
        }
        *alb = c; *rough = s->coat == 0 ? 0.32f : 0.8f; *sheen = s->coat == 0 ? 0.08f : (s->coat == 4 ? 0.4f : (s->coat == 3 ? 0.18f : 0.25f));
        float gl = o->q[14];
        if (gl > 0.0f) *emis = mul(V(1.0f, 0.85f, 0.5f), gl * 3.0f);
        break; }
    case M_NOSE: *alb = V(0.03f, 0.025f, 0.025f); *rough = 0.45f; break;
    case M_EYE: if (which >= 0 && objs[which].type == 20 && objs[which].prm > 7.5f) { *alb = V(0.05f, 0.02f, 0.0f); *emis = objs[which].prm < 8.5f ? V(2.5f, 0.8f, 0.05f) : V(0.6f, 1.6f, 2.5f); break; }
    *alb = V(0.03f, 0.02f, 0.015f); *rough = 0.03f; if (which >= 0 && objs[which].type == 20 && (int)objs[which].prm == 5) { *alb = V(0.06f, 0.03f, 0.01f); *rough = 0.12f; } break;
    case M_EYEW: *alb = V(0.9f, 0.9f, 0.9f); *rough = 0.1f; break;
    case M_TONGUE: *alb = V(0.75f, 0.25f, 0.3f); *rough = 0.25f; break;
    case M_TEETH: case M_WHITE: *alb = V(0.9f, 0.88f, 0.82f); *rough = 0.3f; break;
    case M_FEATHER: {
        const obj *o = &objs[which]; const dogRig *r = &o->rig;
        v3 lp = toLocal(o, p);
        int side = lp.x > 0 ? 1 : 0;
        float t = clampf(len(sub(lp, r->Wr[side])) / (0.95f * DS[(int)o->prm].Hw), 0, 1);
        float barb = 0.85f + 0.3f * vnoise(V(lp.x * 300.0f, lp.y * 300.0f, lp.z * 40.0f));
        v3 c = mixv(V(0.32f, 0.17f, 0.06f), V(0.85f, 0.6f, 0.2f), sstep(0.15f, 0.85f, t));
        c = mixv(c, V(0.12f, 0.07f, 0.04f), sstep(0.88f, 1.0f, t) * 0.7f);
        *alb = mul(c, barb); *rough = 0.45f; *sheen = 0.5f; *metal = 0.2f * sstep(0.3f, 0.8f, t);
        if (o->q[14] > 0) *emis = mul(V(1.0f, 0.8f, 0.4f), o->q[14] * 2.0f);
        break; }
    case M_GOLD: if (scene >= 10) { *alb = V(1.0f, 0.68f, 0.08f); *metal = 0.25f; *rough = 0.3f; *sheen = 0.3f; break; } *alb = V(1.0f, 0.66f, 0.2f); *metal = 1; *rough = 0.22f; break;
    case M_IRON: {
        float rust = sstep(0.55f, 0.8f, vnoise(mul(p, 18.0f)));
        *alb = mixv(V(0.25f, 0.25f, 0.27f), V(0.3f, 0.14f, 0.06f), rust * 0.6f); *metal = 1.0f - rust * 0.7f; *rough = 0.35f + 0.4f * rust;
        if (scene == 5 && SP[4] > 0.01f) { // white-hot renewal
            *emis = mul(V(1.0f, 0.45f, 0.1f), SP[4] * 4.0f);
        }
        break; }
    case M_STEEL: *alb = V(0.85f, 0.86f, 0.9f); *metal = 1; *rough = 0.12f; break;
    case M_STONE: {
        float b = vnoise(mul(p, 3.0f)), f = vnoise(mul(p, 25.0f));
        *alb = mul(scene == 2 ? V(0.55f, 0.45f, 0.35f) : V(0.3f, 0.28f, 0.26f), 0.7f + 0.3f * b + 0.15f * f); *rough = 0.85f;
        break; }
    case M_MARBLE: { float v = vnoise(mul(p, 6.0f)); *alb = mul(V(0.85f, 0.8f, 0.72f), 0.85f + 0.2f * v); *rough = 0.35f; break; }
    case M_WOOD: {
        float g = 0.5f + 0.5f * sinf((p.x + p.z) * 40.0f + 6.0f * vnoise(mul(p, 4.0f)));
        *alb = mul(V(0.32f, 0.19f, 0.1f), 0.7f + 0.35f * g); *rough = 0.65f; break; }
    case M_DIRT: { float a = fbm(mul(p, 3.0f)); *alb = mul(scene == 2 ? V(0.42f, 0.32f, 0.22f) : V(0.2f, 0.16f, 0.12f), 0.65f + 0.6f * a); *rough = 0.95f; break; }
    case M_SAND: { float a = fbm(mul(p, 2.5f)); *alb = mul(V(0.5f, 0.42f, 0.32f), 0.7f + 0.5f * a); *rough = 0.95f; break; }
    case M_SNOW: {
        float rk = sstep(0.75f, 0.5f, n.y);
        *alb = mixv(V(0.9f, 0.92f, 0.97f), V(0.25f, 0.24f, 0.25f), rk); *rough = 0.6f; *sheen = 0.2f; break; }
    case M_ROCK: {
        float b = fbm(mul(p, 1.5f)), f = vnoise(mul(p, 20.0f));
        v3 base = scene == 3 ? V(0.12f, 0.13f, 0.14f) : (scene == 4 ? V(0.3f, 0.26f, 0.22f) : V(0.3f, 0.29f, 0.28f));
        *alb = mul(base, 0.55f + 0.6f * b + 0.2f * f);
        if (scene == 5 || scene == 6) { float snow = sstep(0.72f, 0.92f, n.y + 0.35f * (b - 0.5f) + 0.15f * (f - 0.5f)); *alb = mixv(*alb, V(0.72f, 0.74f, 0.8f), snow); }
        if (scene == 4) { float moss = sstep(0.55f, 0.75f, vnoise(mul(p, 3.0f))) * sstep(0.4f, 0.9f, n.y) * SP[1]; *alb = mixv(*alb, V(0.15f, 0.22f, 0.08f), moss * 0.7f); }
        *rough = 0.85f; break; }
    case M_HAY: {
        float s = vnoise(V(p.x * 60.0f, p.y * 15.0f, p.z * 60.0f));
        float dung = sstep(0.55f, 0.7f, vnoise(mul(p, 5.0f)));
        *alb = mixv(mul(V(0.6f, 0.45f, 0.2f), 0.6f + 0.5f * s), V(0.18f, 0.12f, 0.07f), dung * 0.7f); *rough = 0.9f; break; }
    case M_PLANT: { float v = vnoise(mul(p, 12.0f)); *alb = mul(scene == 2 ? V(0.22f, 0.28f, 0.14f) : V(0.12f, 0.25f, 0.07f), 0.6f + 0.6f * v); *rough = 0.8f; *sheen = 0.2f; break; }
    case M_SKIN: case M_BEARD: case M_HAIR: case M_CLOTH: case M_CLOTH2: case M_BOOT: case M_MOUTH: {
        int id = (which >= 0 && (objs[which].type == 21 || objs[which].type == 27)) ? (int)objs[which].prm : 0;
        const charStyle *cs = &CS[id];
        if (which >= 0 && objs[which].type == 28) { *alb = V(0.95f, 0.75f, 0.62f); *rough = 0.5f; break; }
        if (scene == 1 && which < 0) { *alb = V(0.45f, 0.08f, 0.06f); *rough = 0.8f; break; } // rug / banner in chamber
        if (scene == 2 && which < 0) { *alb = V(0.55f, 0.3f, 0.16f); *rough = 0.6f; break; } // amphora
        if (scene == 7 && which < 0) { *alb = V(0.7f, 0.1f, 0.1f); *rough = 0.5f; break; }
        *alb = m == M_SKIN ? cs->skin : m == M_BEARD ? cs->beard : m == M_HAIR ? cs->hair : m == M_CLOTH ? cs->cloth : m == M_CLOTH2 ? cs->cloth2 : m == M_MOUTH ? V(0.25f, 0.03f, 0.04f) : cs->boot;
        *rough = (m == M_SKIN) ? 0.5f : 0.75f;
        if (m == M_BEARD || m == M_HAIR) *alb = mul(*alb, 0.85f + 0.3f * vnoise(mul(p, 60.0f)));
        if (which >= 0 && objs[which].type == 27) { *alb = mul(*alb, 0.5f); *emis = mul(V(0.25f, 0.6f, 0.75f), 0.45f * objs[which].q[18]); }
        if (which >= 0 && objs[which].type == 21 && id == 7) { *emis = mul(V(1.0f, 0.85f, 0.55f), 0.8f * objs[which].q[18]); }
        break; }
    case M_GEM: *alb = V(0.9f, 0.05f, 0.1f); *rough = 0.05f; *emis = V(0.15f, 0.0f, 0.02f); break;
    case M_BLANKET: *alb = V(0.85f, 0.8f, 0.68f); *rough = 0.9f; *sheen = 0.3f; break;
    case M_CLOUD: { float v = fbm(mul(p, 1.5f)); *alb = mul(V(1.0f, 0.95f, 0.88f), 0.85f + 0.2f * v); *rough = 1.0f; *sheen = 0.6f; break; }
    case M_BONE: *alb = V(0.8f, 0.75f, 0.65f); break;
    default:
        if (m >= M_PAL) { int k = m - M_PAL; *alb = PAL[k]; *rough = PALR[k]; if (PALE[k]) *emis = mul(PAL[k], 3.0f); if (k == P_CLOUD) *sheen = 0.3f; if (k == P_HFUR) *sheen = 0.25f; break; }
        *alb = V(0.5f, 0.5f, 0.5f);
    }
}
static v3 ambientSky(v3 n) { return mixv(LT.gndCol, LT.skyCol, n.y * 0.5f + 0.5f); }

static v3 shadePoint0(v3 p, v3 rd, int m, int which, v3 *glow, float pixScale);
static v3 shadePoint(v3 p, v3 rd, int m, int which, v3 *glow, float pixScale) {
    if (scene == 15 && which < 0) { // lineup floor: dark with a faint glowing grid
        *glow = V(0, 0, 0);
        float gx = fabsf(fmodf(fabsf(p.x), 1.0f) - 0.5f), gz = fabsf(fmodf(fabsf(p.z), 1.0f) - 0.5f);
        float line = sstep(0.47f, 0.5f, fmaxf(gx, gz)) * expf(-len2(p.x - 3.0f, p.z) * 0.08f);
        return add(V(0.02f, 0.01f, 0.05f), mul(V(0.4f, 0.2f, 0.9f), line * 0.5f));
    }
    if (scene != 15 || which < 0) return shadePoint0(p, rd, m, which, glow, pixScale);
    float fill = clampf(SP[which < 8 ? which : 7], 0, 1);
    v3 col = V(0, 0, 0);
    if (fill > 0.001f) col = mul(shadePoint0(p, rd, m, which, glow, pixScale), fill); else *glow = V(0, 0, 0);
    v3 n = calcNormal(p, fmaxf(0.0008f, pixScale * 0.6f));
    float rim = powf(1.0f - clampf(-dot(n, rd), 0, 1), 3.0f);
    col = add(col, mul(V(0.55f, 0.35f, 1.0f), rim * 0.6f * (1.0f - fill)));
    return col;
}
// ---- HQ look ----------------------------------------------------------------------
static v3 R_ro, R_fw, R_rt, R_up;
static float shadowHQ(v3 ro, v3 rd, float tmax, float k) {      // many small steps, no jumps when a bounding sphere is entered
    float res = 1.0f, t = 0.02f; gShadow = 1;
    for (int i = 0; i < 170 && t < tmax; i++) {
        v3 p = add(ro, mul(rd, t)); float near = 1e9f, ex = 1e9f, reach = 0.12f + t / k;
        for (int j = 0; j < nobj; j++) { obj *o = &objs[j]; v3 lp = toLocal(o, p); float bl = (len(sub(lp, o->bc)) - o->bound) * o->s;
            if (bl > reach) { near = fminf(near, bl - reach * 0.6f); continue; }
            hit h = objSDF(o, lp); if (h.m != M_NONE) ex = fminf(ex, h.d * o->s); }
        float he = envSDF(p).d; if (t < 0.12f) he = fmaxf(he, 0.02f);
        float d = fminf(ex, he); if (d < 0.0006f) { gShadow = 0; return 0; }
        res = fminf(res, k * d / t); t += clampf(fminf(d, near) * 0.65f, 0.006f, 0.35f);
    }
    gShadow = 0; res = clampf(res, 0, 1); return res * res * (3 - 2 * res);
}
static v3 bump(v3 n, v3 g, float a) { g = sub(g, mul(n, dot(g, n))); return norm(sub(n, mul(g, a))); }
static float detailH(v3 l, int kind) {                          // height fields for small relief
    if (kind == 0) { float a = l.x * 7.0f + l.z * 5.0f + 1.6f * sinf(l.y * 3.0f); return 0.5f * sinf(a + 2.2f * vnoise(mul(l, 3.0f))) * vnoise(V(l.x * 2.5f, l.y * 1.6f, l.z * 2.5f)); }  // cloth folds
    if (kind == 1) return fbm(mul(l, 5.0f)) + 0.10f * vnoise(mul(l, 14.0f));                                              // stone
    return fbm(V(l.x * 26.0f, l.y * 2.5f, l.z * 26.0f));                                                                  // wood grain
}
static v3 detailG(v3 l, int kind) { float e = 0.012f, h = detailH(l, kind); return mul(V(detailH(add(l, V(e, 0, 0)), kind) - h, detailH(add(l, V(0, e, 0)), kind) - h, detailH(add(l, V(0, 0, e)), kind) - h), 1 / e); }
static v3 shadeHQ(v3 p, v3 rd, int m, int which, v3 n, v3 alb, float metal, v3 emis, v3 *glow, float pixScale) {
    v3 l = which >= 0 ? toLocal(&objs[which], p) : p; int type = which >= 0 ? objs[which].type : 0, prop = type == 37 ? (int)(objs[which].prm + 0.5f) : 0;
    *glow = V(0, 0, 0); float night = scene == 10 ? SP[5] : 0;
    if (prop == 20) { v3 fc = m == PM(P_ORANGE) ? V(1.0f, 0.16f, 0.01f) : V(1.15f, 0.72f, 0.05f); *glow = mul(fc, 0.5f); return mul(fc, 1.3f); }
    int eye = m == M_EYE || ((type == 21 || type == 37) && (m == PM(P_WHITE) || m == PM(P_DARK)) && type == 21), cloth = m == M_CLOTH || m == M_CLOTH2, cloud = type == 32 || m == PM(P_CLOUD);
    float fade = clampf(1.0f - pixScale * 60.0f, 0, 1), relief = 0;
    // surface detail
    if (cloth) { n = bump(n, detailG(l, 0), 0.10f * fade); alb = mul(alb, 0.93f + 0.14f * vnoise(mul(l, 60.0f))); }
    else if (m == M_SKIN) alb = mixv(alb, vmul(alb, V(1.15f, 0.72f, 0.66f)), 0.35f * vnoise(mul(l, 4.0f)));
    else if (m == PM(P_ROCKL) || m == PM(P_ROCKB) || m == PM(P_MARBLE)) {
        float row = floorf(l.y / 0.42f), fx = fabsf(n.x) > 0.7f ? l.z : l.x, bx = fx / 0.62f + 0.5f * fmodf(fabsf(row), 2.0f), jy = fabsf(l.y / 0.42f - row - 0.5f), jx = fabsf(bx - floorf(bx) - 0.5f);
        float wob = 0.02f * vnoise(mul(l, 9.0f)), joint = prop == 24 || prop == 31 ? sstep(0.455f + wob, 0.485f + wob, fmaxf(jy, jx)) : 0;
        float tone = prop == 32 ? 0.5f : hash3((int)row, (int)floorf(bx), 7), cr = fabsf(fbm(mul(l, 2.3f)) - 0.5f); relief = joint;
        if (prop != 32) n = bump(n, detailG(l, 1), 0.035f * fade); alb = mul(alb, (0.80f + 0.30f * tone) * (0.86f + 0.28f * fbm(mul(l, 6.0f)))); alb = mul(alb, 1 - 0.55f * joint); cr = fabsf(vnoise(add(mul(l, 1.9f), mul(V(vnoise(mul(l, 6.0f)), vnoise(add(mul(l, 6.0f), V(4, 4, 4))), 0), 0.5f))) - 0.5f); alb = mul(alb, 1 - 0.0f * cr);
        if (prop != 32) alb = mixv(alb, V(0.12f, 0.30f, 0.06f), 0.6f * sstep(0.5f, 0.72f, fbm(add(mul(l, 1.7f), V(3, 1, 2)))) * sstep(1.4f, 0.0f, l.y));
        if (prop == 32 && n.y > 0.9f && l.y > -0.03f) { float tx = l.x / 0.62f + 0.5f, tz = l.z / 0.62f, ex = fabsf(tx - roundf(tx)), ez = fabsf(tz - roundf(tz)); int ck = ((int)floorf(tx) + (int)floorf(tz)) & 1; float tn = 0.88f + 0.2f * hash3((int)floorf(tx), (int)floorf(tz), 3);
            alb = mul(ck ? V(0.62f, 0.33f, 0.17f) : V(0.80f, 0.56f, 0.32f), tn); alb = mul(alb, 0.72f * (1 - 0.55f * sstep(0.025f, 0.010f, fminf(ex, ez)))); }
        else if (prop == 32 && n.y < 0.5f) alb = V(0.72f, 0.45f, 0.26f);
    } else if (m == PM(P_TRUNK) || m == PM(P_BARK) ) { if (type == 21 || prop == 30 || prop == 36 || prop == 39) alb = mul(alb, 0.88f + 0.24f * fbm(mul(l, 9.0f))); else if (prop != 23) { n = bump(n, detailG(l, 2), 0.05f * fade); alb = mul(alb, 0.75f + 0.5f * detailH(l, 2)); } else alb = mul(alb, 0.82f + 0.36f * fbm(V(l.x * 18.0f, l.y * 7.0f, l.z * 18.0f))); }
    else if (m == M_HAIR || m == M_BEARD) { float st = vnoise(V(l.x * 38.0f, l.y * 5.0f, l.z * 38.0f)); alb = mul(alb, 0.72f + 0.6f * st); }
    else if (m == PM(P_GRASS) && which < 0) {
        float a = fbm(V(p.x * 0.7f, 0, p.z * 0.7f)), b = fbm(V(p.x * 3.1f + 7, 0, p.z * 3.1f)), bl = vnoise(V(p.x * 55.0f + 3.0f * vnoise(V(p.x * 6.0f, 1, p.z * 6.0f)), 0, p.z * 11.0f));
        alb = mixv(V(0.10f, 0.36f, 0.05f), V(0.36f, 0.62f, 0.08f), clampf(0.15f + 0.5f * a + 0.5f * b, 0, 1)); alb = mixv(alb, V(0.50f, 0.56f, 0.12f), 0.35f * sstep(0.55f, 0.75f, a));
        alb = mul(alb, 1 + 0.55f * (bl - 0.5f) * fade); n = bump(n, V(0.5f * (b - 0.5f), 0, 0.5f * (a - 0.5f)), 0.5f);
    } else if (m == PM(P_LEAF) && which < 0) alb = mixv(V(0.10f, 0.40f, 0.05f), V(0.42f, 0.68f, 0.10f), clampf(p.y * 6.0f, 0, 1));
    else if (m >= M_PAL && !cloud && !eye) alb = mul(alb, 0.88f + 0.24f * vnoise(mul(l, 7.0f)));
    if (scene == 18 && SP[6] > 0.5f && which < 0) {                // seasons: 1 autumn 2 winter 3 spring
        int sn = (int)(SP[6] + 0.5f), gr = m == PM(P_GRASS), lf = m == PM(P_LEAF), tr = m == PM(P_TREE); float v = alb.y;
        if (sn == 1 && (gr || lf)) alb = mul(V(0.95f, 0.55f, 0.10f), 0.35f + v); if (sn == 1 && tr) alb = mul(V(1.0f, 0.24f, 0.03f), 0.5f + v);
        if (sn == 2 && gr) alb = mixv(V(0.86f, 0.91f, 1.0f), alb, 0.12f); if (sn == 2 && lf) alb = mixv(alb, V(0.75f, 0.85f, 0.95f), 0.55f); if (sn == 2 && tr) alb = mixv(alb, V(0.9f, 0.95f, 1.0f), sstep(-0.1f, 0.4f, n.y));
        if (sn == 3 && tr) alb = mul(V(1.0f, 0.45f, 0.62f), 0.6f + v); }
    // one key light with a direction, cool fill, bounce, contact shadow
    v3 L = LT.sunDir; float ndl = dot(n, L), sh = 1, ao = calcAO(p, n), ndv = clampf(-dot(n, rd), 0, 1);
    if (ndl > -0.05f) sh = shadowHQ(add(p, mul(n, 0.022f)), L, 13.0f, 9.0f);
    float key = sstep(cloud ? -0.25f : 0.0f, cloud ? 0.35f : (which < 0 ? 0.35f : 0.13f), ndl) * sh;
    float form = 0.80f + 0.28f * sstep(0.25f, 0.95f, ndl);
    if (which < 0) { v3 q = sub(p, V(0, 0, -0.3f)); float away = sstep(2.2f, 5.5f, len2(q.x, q.z)), gob = sstep(0.36f, 0.58f, fbm(V(p.x * 0.33f + 4.0f, 0, p.z * 0.33f))); key *= 1 - 0.6f * away * (1 - gob); }   // light pools round the actors
    v3 keyC = mixv(V(1.40f, 1.10f, 0.70f), V(0.62f, 0.76f, 1.28f), night), fill = mixv(V(0.17f, 0.22f, 0.44f), V(0.10f, 0.13f, 0.36f), night);
    v3 bc = scene == 18 ? V(0.13f, 0.19f, 0.04f) : mixv(V(0.22f, 0.24f, 0.30f), V(0.05f, 0.06f, 0.18f), night);
    v3 amb = add(mul(fill, 0.72f + 0.38f * n.y), mul(bc, clampf(0.5f - 0.6f * n.y, 0, 1)));
    if (eye) { amb = mul(add(amb, V(0.16f, 0.16f, 0.16f)), 1.25f); }
    if (cloud) amb = add(amb, mul(fill, 0.55f));
    v3 light = add(mul(keyC, key * form), mul(amb, 0.25f + 0.75f * ao));
    if (m == M_SKIN && ndl > -0.25f) light = add(light, mul(V(0.30f, 0.06f, 0.02f), sstep(-0.25f, 0.02f, ndl) * sstep(0.20f, 0.02f, ndl) * sh));       // warm edge where light meets shadow on skin
    v3 c = vmul(alb, light);
    v3 hv = norm(sub(L, rd)); float nh = clampf(dot(n, hv), 0, 1);
    if (m == M_GOLD || metal > 0.5f || (type == 21 && cloth && alb.z < 0.3f * alb.x && alb.y > 0.5f * alb.x)) {
        v3 rf = sub(rd, mul(n, 2 * dot(rd, n))); float up = sstep(-0.25f, 0.55f, rf.y); if (m == M_GOLD || metal > 0.5f) c = vmul(c, mixv(V(0.62f, 0.45f, 0.32f), V(1.18f, 1.12f, 1.0f), up)); c = add(c, mul(V(1.4f, 1.2f, 0.7f), (m == M_GOLD ? 0.9f : 0.12f) * sstep(0.93f, 0.97f, nh) * sh)); }
    if (m == M_SKIN || m == M_GEM || m == PM(P_RED)) c = add(c, mul(keyC, 0.16f * sstep(0.955f, 0.985f, nh) * sh));
    if (m == PM(P_WHITE) && type == 21) c = add(c, mul(keyC, 0.2f * sstep(0.97f, 0.985f, nh)));
    // rim from behind, on the side away from the key
    float sd = dot(L, R_rt) > 0 ? -1.0f : 1.0f; v3 RL = norm(add(add(mul(R_rt, 0.75f * sd), mul(R_up, 0.45f)), mul(R_fw, 0.8f)));
    if (which >= 0 && !cloud) { float r = sstep(0.52f, 0.70f, 1 - ndv) * sstep(0.10f, 0.45f, dot(n, RL)) * (0.35f + 0.65f * ao); c = add(c, vmul(add(mul(alb, 0.7f), V(0.16f, 0.16f, 0.16f)), mul(mixv(V(0.75f, 1.05f, 1.45f), V(0.6f, 0.8f, 1.6f), night), r))); }
    c = add(c, emis); *glow = mul(emis, 0.35f); if (m == M_GOLD) *glow = add(*glow, mul(c, 0.05f * key));
    (void)relief; return c;
}
static v3 shadePoint0(v3 p, v3 rd, int m, int which, v3 *glow, float pixScale) {
    v3 n = calcNormal(p, fmaxf(0.0008f, pixScale * 0.6f));
    v3 alb, emis; float rough, metal, sheen;
    materialProps(m, p, n, which, &alb, &rough, &metal, &emis, &sheen);
    *glow = V(0, 0, 0);
    if (m == M_GLOWSOUL) { *glow = mul(emis, 0.5f); return emis; }
    if (m >= M_PAL && PALE[m - M_PAL]) { float ndv0 = clampf(-dot(n, rd), 0, 1); v3 e = mul(mixv(V(1.0f, 0.3f, 0.02f), V(1.0f, 0.85f, 0.35f), powf(ndv0, 0.6f)), 1.6f); *glow = mul(e, 0.18f); return e; }
    if (m == M_FLAME) { v3 lp = which >= 0 ? toLocal(&objs[which], p) : p; float k = clampf((lp.y - 0.1f) / 0.2f, 0, 1);
        v3 fc = mixv(V(3.0f, 1.6f, 0.5f), V(1.6f, 0.35f, 0.05f), k); *glow = mul(fc, 0.6f); return fc; }
    if (HQ && (scene == 10 || scene == 12 || scene == 18)) return shadeHQ(p, rd, m, which, n, alb, metal, emis, glow, pixScale);
#ifdef NOAO
    float ao = 1.0f;
#else
    float ao = calcAO(p, n);
#endif
    float ndv = clampf(-dot(n, rd), 0, 1);
    v3 F0 = metal > 0.5f ? alb : V(0.04f, 0.04f, 0.04f);
    float fres = powf(1 - ndv, 5);
    v3 F = add(F0, mul(sub(V(1, 1, 1), F0), fres * (1 - rough * 0.7f)));
    // sun
    float ndl = dot(n, LT.sunDir);
    v3 col = V(0, 0, 0);
    v3 sunC = LT.sunCol;
    float wrap = (m == M_FUR || m == M_SKIN || m == M_CLOTH || m == M_CLOTH2) ? 0.25f : 0.0f;
    float dif = clampf((ndl + wrap) / (1 + wrap), 0, 1);
    int toon = which >= 0 && ((objs[which].type == 21 && objs[which].prm >= 40) || (objs[which].type == 37 && (int)(objs[which].prm + 0.5f) >= 17) || objs[which].type == 32);
    float sh = 1.0f;
#ifndef NOSHADOW
    if (dif > 0.001f && len(sunC) > 0.05f) sh = softShadow(add(p, mul(n, (m == M_FUR || m == M_BEARD || m == M_HAIR || m == M_HAY || m == M_PLANT) ? 0.04f : 0.01f)), LT.sunDir, 12.0f, 6.0f);
#endif
    if (toon && m != M_GEM) {   // three flat tones: shadow, base, light. No specular, one bright rim
        if (objs[which].type == 32) { float up = n.y * 0.6f + 0.4f * ndl; float w = sstep(-0.12f, -0.02f, up); *glow = V(0, 0, 0); v3 cw = mixv(V(0.80f, 0.93f, 1.12f), V(1.22f, 1.22f, 1.22f), w); if (scene == 10 && SP[5] > 0) cw = mixv(cw, mul(V(0.34f, 0.38f, 0.85f), 0.7f + 0.3f * w), SP[5]); return cw; }
        if (objs[which].type == 37 && (int)(objs[which].prm + 0.5f) == 20) { v3 fc = m == PM(P_ORANGE) ? V(1.0f, 0.16f, 0.01f) : V(1.15f, 0.72f, 0.05f); *glow = mul(fc, 0.2f); return fc; }
        float lit = sstep(0.16f, 0.21f, dif * (0.35f + 0.65f * sh)), hi = sstep(0.74f, 0.78f, dif * sh);
        v3 base = mul(alb, 0.60f + 0.30f * lit + 0.16f * hi);
        v3 c = vmul(base, V(0.93f + 0.14f * lit, 0.90f + 0.12f * lit, 1.04f - 0.04f * lit));
        c = add(c, mul(V(0.9f, 0.85f, 0.7f), sstep(0.62f, 0.70f, 1 - ndv) * 0.22f));
        *glow = V(0, 0, 0); return c;
    }
    v3 hvec = norm(sub(LT.sunDir, rd));
    float spec = powf(fmaxf(dot(n, hvec), 0), 2.0f / (rough * rough * rough + 0.002f)) * (1.0f - rough * 0.6f);
    col = add(col, mul(vmul(sunC, mul(alb, (1 - metal))), dif * sh));
    col = add(col, mul(vmul(sunC, F), spec * sh * dif * 1.5f));
    // ambient
    v3 amb = ambientSky(n);
    col = add(col, mul(vmul(amb, mul(alb, 1 - metal)), ao * 1.2f));
    // env reflection for metals
    if (metal > 0.1f || rough < 0.3f) {
        v3 refl = sub(rd, mul(n, 2 * dot(rd, n)));
        v3 gtmp; v3 e = sky(refl, &gtmp);
        e = mixv(e, ambientSky(refl), clampf(rough * 1.5f, 0, 1));
        col = add(col, mul(vmul(F, e), ao * (metal > 0.5f ? 1.0f : 0.4f)));
    }
    // point lights
    for (int i = 0; i < LT.npl; i++) {
        v3 lv = sub(LT.pl[i].pos, p); float dl = len(lv); v3 l = mul(lv, 1.0f / dl);
        float nl = clampf((dot(n, l) + wrap) / (1 + wrap), 0, 1);
        if (nl <= 0) continue;
        float att = 1.0f / (1.0f + dl * dl * 0.6f);
        float s2 = 1.0f;
        if (LT.pl[i].shadow) s2 = softShadow(add(p, mul(n, 0.01f)), l, dl - 0.05f, 8.0f);
        v3 hv = norm(sub(l, rd)); float sp2 = powf(fmaxf(dot(n, hv), 0), 2.0f / (rough * rough * rough + 0.002f)) * (1 - rough * 0.6f);
        col = add(col, mul(vmul(LT.pl[i].col, add(mul(alb, (1 - metal) * nl), mul(F, sp2 * nl))), att * s2));
    }
    // sheen / rim (fur, cloth)
    if (sheen > 0) {
        float rim = powf(1 - ndv, 3.0f);
        col = add(col, mul(vmul(add(LT.sunCol, mul(amb, 2.0f)), alb), rim * sheen * 0.8f * (0.3f + 0.7f * sh)));
    }
    // subsurface-ish for skin/tongue/ears backlit
    if (m == M_TONGUE || m == M_SKIN) col = add(col, mul(vmul(alb, LT.sunCol), clampf(-ndl, 0, 1) * 0.12f));
    // water caustic tint for underworld near river
    if (scene == 3) { float riv = sstep(1.5f, 0.0f, p.y + 0.0f) * sstep(3.0f, 0.5f, fabsf(p.x)); col = add(col, mul(vmul(alb, V(0.1f, 0.6f, 0.55f)), riv * (0.6f + 0.4f * vnoise(V(p.x * 4.0f, gtime, p.z * 4.0f))))); }
    if (m >= M_PAL) { float rim = powf(1 - ndv, 3.0f); col = add(col, mul(V(1.0f, 0.85f, 0.65f), rim * 0.45f * (m == PM(P_CLOUD) ? 0.4f : 1.0f))); }
    col = add(col, emis);
    *glow = mul(emis, 0.35f);
    if (m == M_GOLD) *glow = add(*glow, mul(col, 0.06f));
    return col;
}

// ---------------------------- raymarch ------------------------------------------------
static inline float aces(float x) { float a = 2.51f, b = 0.03f, c = 2.43f, d = 0.59f, e = 0.14f; return clampf((x * (a * x + b)) / (x * (c * x + d) + e), 0, 1); }
static inline uint8_t toSRGB(float x) { x = clampf(x, 0, 1); x = x <= 0.0031308f ? 12.92f * x : 1.055f * powf(x, 1 / 2.4f) - 0.055f; return (uint8_t)(x * 255.0f + 0.5f); }

static int march(v3 ro, v3 rd, float pixAng, float tmax, float *tOut, int *mOut, int *wOut) {
    float t = 0.02f;
    for (int i = 0; i < 260; i++) {
        v3 p = add(ro, mul(rd, t)); int w;
        hit h = mapScene(p, &w);
        float eps = pixAng * t * 0.4f + 0.0004f;
        if (h.d < eps && h.m != M_NONE) { *tOut = t; *mOut = h.m; *wOut = w; return 1; }
        t += fmaxf(h.d * 0.85f, eps * 0.5f);
        if (t > tmax) break;
    }
    *tOut = t; *mOut = M_NONE; *wOut = -1; return 0;
}
static float waterLevel(void) { if (scene == 13 && SP[2] > 0.5f) return -1e9f; return (scene == 3 || scene == 13 || scene == 14) ? 0.0f : (scene == 18 ? -0.25f : (scene == 2 ? -0.6f : -1e9f)); }

static void renderPixel(v3 ro, v3 rd, float pixAng, v3 *outC, v3 *outG, float *outD) {
    float t; int m, w;
    float tmax = 60.0f;
    int hitS = march(ro, rd, pixAng, tmax, &t, &m, &w);
    v3 col, glow = V(0, 0, 0);
    float wl = waterLevel();
    float tw = (wl > -1e8f && rd.y < -1e-4f) ? (wl - ro.y) / rd.y : 1e9f;
    if (tw > 0 && tw < (hitS ? t : 1e9f) && scene == 3) {
        // glowing underworld river
        v3 pw = add(ro, mul(rd, tw));
        float e = 0.03f;
        float h0 = fbm(V(pw.x * 1.5f, gtime * 0.3f, pw.z * 1.5f - gtime * 0.6f));
        float hx = fbm(V((pw.x + e) * 1.5f, gtime * 0.3f, pw.z * 1.5f - gtime * 0.6f));
        float hz = fbm(V(pw.x * 1.5f, gtime * 0.3f, (pw.z + e) * 1.5f - gtime * 0.6f));
        v3 nw = norm(V(-(hx - h0) / e * 0.05f, 1, -(hz - h0) / e * 0.05f));
        v3 rr = sub(rd, mul(nw, 2 * dot(rd, nw)));
        float t2; int m2, w2; v3 rc;
        if (march(add(pw, mul(nw, 0.02f)), rr, pixAng * 2, 30.0f, &t2, &m2, &w2)) { v3 g2; rc = shadePoint(add(add(pw, mul(nw, 0.02f)), mul(rr, t2)), rr, m2, w2, &g2, pixAng * t2); glow = add(glow, mul(g2, 0.5f)); }
        else { v3 g2; rc = sky(rr, &g2); }
        float fres = 0.05f + 0.95f * powf(1 - clampf(-dot(rd, nw), 0, 1), 5);
        float glowW = 0.5f + 0.5f * fbm(V(pw.x * 0.8f, gtime * 0.2f, pw.z * 0.8f - gtime * 0.4f));
        v3 body = mul(V(0.03f, 0.3f, 0.3f), 0.15f + 0.5f * glowW * glowW);
        col = add(mul(rc, fres), mul(body, 1 - fres));
        glow = add(glow, mul(V(0.03f, 0.3f, 0.3f), glowW * glowW * 0.3f));
        t = tw; hitS = 1; m = M_WATER;
    } else if (tw > 0 && tw < (hitS ? t : 1e9f) && scene == 2) {
        v3 pw = add(ro, mul(rd, tw));
        float nn = vnoise(V(pw.x * 2.0f, gtime * 0.4f, pw.z * 2.0f));
        v3 nw = norm(V((nn - 0.5f) * 0.1f, 1, (vnoise(V(pw.x * 2.0f + 5, gtime * 0.4f, pw.z * 2.0f)) - 0.5f) * 0.1f));
        v3 rr = sub(rd, mul(nw, 2 * dot(rd, nw))); v3 g2; v3 rc = sky(rr, &g2);
        float fres = 0.1f + 0.9f * powf(1 - clampf(-dot(rd, nw), 0, 1), 5);
        col = add(mul(rc, fres), mul(V(0.05f, 0.1f, 0.15f), 1 - fres)); glow = mul(g2, fres);
        t = tw; hitS = 1; m = M_WATER;
    } else if (tw > 0 && tw < (hitS ? t : 1e9f) && (scene == 13 || scene == 14 || scene == 18)) {
        v3 pw = add(ro, mul(rd, tw));
        float wv = 0.5f + 0.25f * sinf(pw.x * 2.0f + gtime * 1.5f) * sinf(pw.z * 1.7f - gtime * 1.2f) + 0.25f * (vnoise(V(pw.x * 3.0f, gtime * 0.5f, pw.z * 3.0f)) - 0.5f) * 2.0f;
        v3 nw = norm(V(0.06f * cosf(pw.x * 2.0f + gtime * 1.5f), 1, 0.06f * cosf(pw.z * 1.7f - gtime * 1.2f) + 0.04f * (wv - 0.5f)));
        v3 rr = sub(rd, mul(nw, 2 * dot(rd, nw)));
        float t2; int m2, w2; v3 rc, g2 = V(0, 0, 0);
        if (march(add(pw, mul(nw, 0.02f)), rr, pixAng * 2, 40.0f, &t2, &m2, &w2)) rc = shadePoint(add(add(pw, mul(nw, 0.02f)), mul(rr, t2)), rr, m2, w2, &g2, pixAng * t2);
        else rc = sky(rr, &g2);
        float fres = 0.08f + 0.92f * powf(1 - clampf(-dot(rd, nw), 0, 1), 4);
        v3 body = scene == 13 ? V(0.02f, 0.06f, 0.18f) : (scene == 18 ? V(0.05f, 0.3f, 0.4f) : mul(V(0.05f, 0.45f, 0.85f), 0.25f + 0.6f * wv * wv));
        col = add(mul(rc, fres), mul(body, 1 - fres));
        glow = mul(g2, fres * 0.8f);
        if (scene == 14) glow = add(glow, mul(V(0.05f, 0.4f, 0.8f), wv * wv * 0.25f));
        t = tw; hitS = 1; m = M_WATER;
    } else if (hitS) {
        v3 p = add(ro, mul(rd, t));
        col = shadePoint(p, rd, m, w, &glow, pixAng * t);
    } else {
        col = sky(rd, &glow); t = 1e4f;
    }
    // fog
    if (m != M_NONE || hitS) {
        float f = 1.0f - expf(-LT.fogD * fmaxf(t - 1.0f, 0));
        float sunAmt = powf(fmaxf(dot(rd, LT.sunDir), 0), 8.0f);
        v3 fc = add(LT.fogCol, mul(LT.sunCol, sunAmt * 0.15f));
        col = mixv(col, fc, f);
        glow = mul(glow, 1 - f);
    }
    // volumetric-ish glow from point lights (halo)
    for (int i = 0; i < LT.npl; i++) {
        v3 lp = sub(LT.pl[i].pos, ro); float tc = dot(lp, rd);
        if (tc < 0 || tc > t) continue;
        float d2 = len(sub(lp, mul(rd, tc)));
        float hal = expf(-d2 * d2 / (LT.pl[i].rad * LT.pl[i].rad + 0.02f)) * 0.08f;
        glow = add(glow, mul(LT.pl[i].col, hal));
    }
    if (HQ && scene == 18 && hitS && (m == M_WATER || (w < 0 && (m == PM(P_GRASS) || m == PM(P_SAND))))) glow = V(0, 0.0100f, 0);   // ground and water (green = 1): no ink line between them
    if (HQ && scene == 18 && hitS && (m == PM(P_LEAF) || m == PM(P_WHITE) || m == PM(P_PINK) || m == PM(P_YELLOW)) && w < 0 && ro.y + rd.y * t < 0.4f) glow = V(0, 0, 0.0100f);   // marks grass and flowers (blue = 1): they get no ink line
    *outC = col; *outG = glow; *outD = t;
}

#ifdef _WIN32
#include <windows.h>
#endif
static float R_th, R_aspect, R_pix; static int R_W, R_H;
static uint8_t *R_buf, *R_gbuf, *R_dbuf;
static void onePixel(int x, int y);
// high quality: draw every 2nd pixel, then draw the other three only where something changes (edges, detail); flat areas are blended
static void hqFill(int y) {
    int W = R_W, H = R_H; size_t A = (size_t)y * W;
    for (int x = 0; x < W; x += 2) {
        int x2 = x + 2 < W ? 2 : 0; size_t dn = y + 2 < H ? (size_t)2 * W : 0, c[4] = { A + x, A + x + x2, A + dn + x, A + dn + x + x2 }; int diff = 0;
        for (int k = 0; k < 3 && !diff; k++) { int lo = 255, hi = 0; for (int i = 0; i < 4; i++) { int v = R_buf[c[i] * 3 + k]; if (v < lo) lo = v; if (v > hi) hi = v; } if (hi - lo > 9) diff = 1; }
        if (!diff) { int lo = 255, hi = 0; for (int i = 0; i < 4; i++) { int v = R_dbuf[c[i]]; if (v < lo) lo = v; if (v > hi) hi = v; } if (hi - lo > 2) diff = 1; }
        if (diff) { onePixel(x + 1, y); onePixel(x, y + 1); onePixel(x + 1, y + 1); continue; }
        size_t a = c[0] + 1, b = c[0] + W, e = b + 1;
        for (int k = 0; k < 3; k++) { uint8_t *p[2] = { R_buf, R_gbuf }; for (int q = 0; q < 2; q++) { uint8_t *B = p[q]; int v0 = B[c[0]*3+k], v1 = B[c[1]*3+k], v2 = B[c[2]*3+k], v3_ = B[c[3]*3+k];
            B[a*3+k] = (v0 + v1 + 1) / 2; B[b*3+k] = (v0 + v2 + 1) / 2; B[e*3+k] = (v0 + v1 + v2 + v3_ + 2) / 4; } }
        R_dbuf[a] = (R_dbuf[c[0]] + R_dbuf[c[1]]) / 2; R_dbuf[b] = (R_dbuf[c[0]] + R_dbuf[c[2]]) / 2; R_dbuf[e] = (R_dbuf[c[0]] + R_dbuf[c[3]]) / 2;
    }
}
static void renderRow(int y) { for (int x = 0; x < R_W; x++) onePixel(x, y); }
static void onePixel(int x, int y) {
    int W = R_W, H = R_H; float th = R_th, aspect = R_aspect;
    {
        float u = (2 * (x + 0.5f) / W - 1) * aspect * th, v = (1 - 2 * (y + 0.5f) / H) * th;
        v3 rd = norm(add(R_fw, add(mul(R_rt, u), mul(R_up, v))));
        v3 c, g; float d;
        renderPixel(R_ro, rd, R_pix, &c, &g, &d);
        size_t idx = (size_t)y * W + x;
        float ex = LT.exposure;
        R_buf[idx * 3 + 0] = toSRGB(aces(c.x * ex)); R_buf[idx * 3 + 1] = toSRGB(aces(c.y * ex)); R_buf[idx * 3 + 2] = toSRGB(aces(c.z * ex));
        R_gbuf[idx * 3 + 0] = (uint8_t)(clampf(g.x * 0.5f, 0, 1) * 255); R_gbuf[idx * 3 + 1] = (uint8_t)(clampf(g.y * 0.5f, 0, 1) * 255); R_gbuf[idx * 3 + 2] = (uint8_t)(clampf(g.z * 0.5f, 0, 1) * 255);
        float dd = clampf(logf(1.0f + d) / logf(61.0f), 0, 1);
        R_dbuf[idx] = (uint8_t)(dd * 255);
    }
}
#ifdef _WIN32
static volatile LONG R_next;
static DWORD WINAPI rowWorker(LPVOID p) { (void)p; for (;;) { LONG y = InterlockedIncrement(&R_next) - 1; if (y >= R_H) break; renderRow((int)y); } return 0; }
static void renderAll(void) {
    static int nt = 0; if (!nt) { SYSTEM_INFO si; GetSystemInfo(&si); nt = si.dwNumberOfProcessors; if (nt < 1) nt = 1; if (nt > 64) nt = 64; }
    HANDLE hs[64]; R_next = 0;
    for (int i = 0; i < nt; i++) hs[i] = CreateThread(NULL, 0, rowWorker, NULL, 0, NULL);
    WaitForMultipleObjects(nt, hs, TRUE, INFINITE);
    for (int i = 0; i < nt; i++) CloseHandle(hs[i]);
}
#else
static void renderAll(void) {
    if (HQ && R_W % 2 == 0 && R_H % 2 == 0) {
        #pragma omp parallel for schedule(dynamic, 4)
        for (int y = 0; y < R_H; y += 2) for (int x = 0; x < R_W; x += 2) onePixel(x, y);
        #pragma omp parallel for schedule(dynamic, 4)
        for (int y = 0; y < R_H; y += 2) hqFill(y);
        return;
    }
    #pragma omp parallel for schedule(dynamic, 2)
    for (int y = 0; y < R_H; y++) renderRow(y);
}
#endif

int main(void) {
#ifdef _WIN32
    _setmode(_fileno(stdout), _O_BINARY);
#endif
    initDogs(); initChars(); initPal(); { const char *e = getenv("HQ"); HQ = e && e[0] == '1'; }
    static char line[65536];
    uint8_t *buf = NULL, *gbuf = NULL, *dbuf = NULL; int bw = 0, bh = 0;
    while (fgets(line, sizeof line, stdin)) {
        int W, H, n, off; float cx, cy, cz, tx, ty, tz, fov; char *s = line;
        if (sscanf(s, "%d %d %f %f %f %f %f %f %f %d %f%n", &W, &H, &cx, &cy, &cz, &tx, &ty, &tz, &fov, &scene, &gtime, &off) < 11) continue;
        s += off;
        for (int k = 0; k < 8; k++) { sscanf(s, "%f%n", &SP[k], &off); s += off; }
        if (SP[7] > 0.5f) { PAL[P_DRAGON] = V(0.16f, 0.06f, 0.22f); PAL[P_DRAGONB] = V(0.45f, 0.2f, 0.5f); PAL[P_FIN] = V(0.6f, 0.05f, 0.35f); }   // Vritra: dark serpent
        else { PAL[P_DRAGON] = V(0.02f, 0.55f, 0.5f); PAL[P_DRAGONB] = V(0.95f, 0.85f, 0.55f); PAL[P_FIN] = V(0.9f, 0.15f, 0.1f); }
        sscanf(s, "%d%n", &n, &off); s += off; nobj = n > MAXOBJ ? MAXOBJ : n;
        for (int i = 0; i < nobj; i++) {
            obj *o = &objs[i];
            sscanf(s, "%d %f %f %f %f %f %f %f %d%n", &o->type, &o->pos.x, &o->pos.y, &o->pos.z, &o->yaw, &o->pitch, &o->s, &o->prm, &o->nq, &off); s += off;
            for (int k = 0; k < 20; k++) o->q[k] = 0;
            o->q[10] = 1; // dog eyes open default
            if (o->type == 21 || o->type == 27) o->q[5] = 1;
            memset(o->q, 0, sizeof o->q);
            for (int k = 0; k < o->nq && k < 65; k++) { sscanf(s, "%f%n", &o->q[k], &off); s += off; }
            o->bc = V(0, 0, 0);
            switch (o->type) {
                case 20: { const dogStyle *ds = &DS[(int)o->prm]; buildDogRig(ds, o->q, &o->rig);
                           o->bc = V(0, ds->Hw * 0.55f, 0.05f); o->bound = ds->Lb * 0.5f + ds->neckL + ds->headL + ds->muzL + ds->Hw * 0.6f + 0.15f + (ds->wings ? 0.6f * ds->Hw : 0); break; }
                case 21: case 27: o->bound = 1.6f; o->bc = V(0, 1.1f, 0); if (o->q[8] > 0.5f || o->prm > 12.5f) o->bound = 2.4f; break;
                case 22: o->bc = mul(V(o->q[0], o->q[1], o->q[2]), 0.5f); o->bound = 0.5f * len(V(o->q[0], o->q[1], o->q[2])) + o->q[6] + 0.2f; break;
                case 23: o->bound = 0.8f; o->bc = V(0, 0.3f, 0); break;
                case 24: o->bound = 0.5f; break;
                case 25: o->bound = 1.0f; o->bc = V(0, 0.3f, 0); break;
                case 26: o->bound = 2.8f; o->bc = V(0, 1.9f, 0.2f); break;
                case 28: o->bound = 0.4f; break;
                case 29: o->bound = 1.0f; o->bc = V(0, 0.5f, 0); break;
                case 30: o->bound = 0.75f; o->bc = V(0, 0.45f, -0.1f); break;
                case 31: o->bound = 1.1f; break;
                case 32: o->bound = 1.3f; o->bc = V(0, 0.3f, 0); break;
                case 33: o->bound = 6.5f; o->bc = V(0, 0.5f, 0); break;
                case 34: o->bound = 1.05f; break;
                case 35: o->bound = 3.4f; o->bc = V(0.3f, 1.2f, 0); break;
                case 36: o->bound = 0.4f; break;
                case 37: { int k = (int)(o->prm + 0.5f); o->bound = k == 23 ? 1.25f : k == 24 ? 4.8f : k == 25 ? 1.5f : k == 26 ? 0.5f : k == 27 ? 0.7f : k == 28 ? 1.9f : k == 29 ? 3.0f : k == 19 ? 0.85f : k == 20 ? 3.2f : k == 21 ? 2.2f : k == 22 ? 9.0f : k == 14 ? 14.5f : k == 15 ? 5.5f : k == 17 ? 1.9f : k == 1 ? 3.8f : (k == 5 ? 2.9f : (k == 0 ? 1.0f : (k == 4 ? 0.7f : (k == 6 ? 7.5f : (k == 9 ? 3.8f : (k == 8 ? 0.3f : 1.5f)))))); o->bc = k == 23 ? V(0, 0.55f, 0) : k == 24 ? V(0, 2.0f, 0) : k == 25 ? V(0, 1.1f, 0) : (k == 26 || k == 29) ? V(0, 0, 0) : k == 27 ? V(0.1f, 0.2f, 0) : k == 28 ? V(0, -1.0f, 0) : k == 19 ? V(0, 0.2f, 0) : k == 20 ? V(0, -1.2f, 0) : k == 21 ? V(0, 0.8f, 0) : k == 22 ? V(0, -4.0f, 0) : k == 14 ? V(0, 7.0f, 0) : k == 15 ? V(0, 2.2f, -0.6f) : k == 17 ? V(0, -0.3f, 0) : k == 1 ? V(0, 2.0f, 0) : (k == 5 ? V(0, 1.35f, 0) : (k == 0 ? V(0, 0.4f, 0) : (k == 6 ? V(0.3f, 3.3f, 0) : (k == 9 ? V(0, 1.8f, 0) : (k == 7 ? V(0, 1.3f, 0) : V(0, 0, 0))))));
                    if (k >= 30) { static const float B[10] = {1.75f, 21.0f, 5.6f, 1.5f, 0.75f, 14.0f, 1.45f, 0.55f, 0.42f, 0.25f}, Y[10] = {0.85f, 4.0f, -2.2f, 1.1f, 0.3f, 12.0f, 0, 0.1f, 0.1f, 0}; o->bound = B[k - 30]; o->bc = V(0, Y[k - 30], 0); } break; }
                case 38: o->bound = 1.2f; o->bc = V(0, 0.3f, 0.2f); break;
                case 39: o->bound = 1.2f; o->bc = V(0, 0.6f, 0.1f); break;
                default: o->bound = 1.0f;
            }
        }
        setupLighting();
        if (W != bw || H != bh) { free(buf); free(gbuf); free(dbuf); buf = malloc((size_t)W * H * 3); gbuf = malloc((size_t)W * H * 3); dbuf = malloc((size_t)W * H); bw = W; bh = H; }
        v3 ro = V(cx, cy, cz);
        v3 fw = norm(sub(V(tx, ty, tz), ro));
        v3 rt = norm(cross(fw, V(0, 1, 0)));
        v3 up = cross(rt, fw);
        float th = tanf(fov * 0.5f * 3.14159265f / 180.0f);
        float aspect = (float)W / H, pixAng = 2 * th / H;
        R_ro = ro; R_fw = fw; R_rt = rt; R_up = up; R_th = th; R_aspect = aspect; R_pix = pixAng; R_W = W; R_H = H;
        R_buf = buf; R_gbuf = gbuf; R_dbuf = dbuf;
        renderAll();
        fwrite(buf, 1, (size_t)W * H * 3, stdout); fwrite(gbuf, 1, (size_t)W * H * 3, stdout); fwrite(dbuf, 1, (size_t)W * H, stdout);
        fflush(stdout);
    }
    return 0;
}
