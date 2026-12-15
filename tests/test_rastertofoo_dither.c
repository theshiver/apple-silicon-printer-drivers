/*
 * Standalone bit-identity verification and benchmark harness for read_rgb_page
 * in build/rastertofoo.c.
 *
 * Build & run:
 *   cc -O2 -Wall -Wextra tests/test_rastertofoo_dither.c -o /tmp/test_rastertofoo_dither
 *   /tmp/test_rastertofoo_dither          # bit-identity tests
 *   /tmp/test_rastertofoo_dither --bench  # bit-identity tests + 3-run benchmarks
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef struct {
    unsigned cupsWidth;
    unsigned cupsHeight;
    unsigned cupsBytesPerLine;
    unsigned HWResolution[2];
    float cupsImagingBBox[4];
    float cupsPageSize[2];
} mock_header_t;

typedef struct {
    const unsigned char *data;
    size_t len;
    size_t pos;
    unsigned lines_read;
} mock_raster_t;

static unsigned mock_read_pixels(mock_raster_t *r, unsigned char *buf, unsigned len)
{
    if (r->pos + len > r->len)
        return 0;
    memcpy(buf, r->data + r->pos, len);
    r->pos += len;
    r->lines_read++;
    return len;
}

/* Baseline read_rgb_page (exact pre-optimization algorithm from build/rastertofoo.c) */
static int read_rgb_page_baseline(mock_raster_t *r, const mock_header_t *h,
                                  unsigned char **planes, unsigned w, unsigned rows)
{
    size_t bpl = (w + 7) / 8;
    unsigned char *line = malloc(h->cupsBytesPerLine);
    unsigned x0 = (unsigned)(h->cupsImagingBBox[0] * h->HWResolution[0] / 72 + 0.5);
    unsigned y0 = (unsigned)((h->cupsPageSize[1] - h->cupsImagingBBox[3]) * h->HWResolution[1] / 72 + 0.5);
    unsigned cw = h->cupsWidth;
    int16_t *err_cur = calloc((size_t)cw * 4, sizeof(int16_t));
    int16_t *err_nxt = calloc((size_t)cw * 4, sizeof(int16_t));

    if (!line || !err_cur || !err_nxt) {
        free(line);
        free(err_cur);
        free(err_nxt);
        return -1;
    }
    for (int p = 0; p < 4; p++)
        memset(planes[p], 0, bpl * rows);
    for (unsigned y = 0; y < h->cupsHeight; y++) {
        if (mock_read_pixels(r, line, h->cupsBytesPerLine) != h->cupsBytesPerLine) {
            free(line);
            free(err_cur);
            free(err_nxt);
            return -1;
        }
        if (y + y0 >= rows)
            continue;
        size_t row_off = (size_t)(y + y0) * bpl;
        int rev = (int)(y & 1);
        int dir = rev ? -1 : 1;
        unsigned x = rev ? cw - 1 : 0;

        memset(err_nxt, 0, (size_t)cw * 4 * sizeof(int16_t));
        for (unsigned i = 0; i < cw; i++, x += (unsigned)dir) {
            unsigned px = x + x0;
            if (px >= w)
                continue;
            const unsigned char *rgb = line + (size_t)x * 3;
            int c = 255 - rgb[0], m = 255 - rgb[1], yy = 255 - rgb[2];
            int k = c < m ? (c < yy ? c : yy) : (m < yy ? m : yy);
            int ch[4] = { c - k, m - k, yy - k, k };
            size_t byte_idx = row_off + (px >> 3);
            unsigned char mask = (unsigned char)(0x80 >> (px & 7));

            for (int p = 0; p < 4; p++) {
                int raw = ch[p];
                if (raw == 0)
                    continue;
                if (raw == 255) {
                    planes[p][byte_idx] |= mask;
                    continue;
                }
                int val = raw + err_cur[(size_t)x * 4 + p];
                int bit = val >= 128;
                if (bit)
                    planes[p][byte_idx] |= mask;
                int e = val - (bit ? 255 : 0);
                int nx = (int)x + dir;
                int bx = (int)x - dir;
                if (nx >= 0 && (unsigned)nx < cw) {
                    err_cur[(size_t)nx * 4 + p] += (int16_t)((e * 7) / 16);
                    err_nxt[(size_t)nx * 4 + p] += (int16_t)(e / 16);
                }
                err_nxt[(size_t)x * 4 + p] += (int16_t)((e * 5) / 16);
                if (bx >= 0 && (unsigned)bx < cw)
                    err_nxt[(size_t)bx * 4 + p] += (int16_t)((e * 3) / 16);
            }
        }
        int16_t *tmp = err_cur;
        err_cur = err_nxt;
        err_nxt = tmp;
    }
    free(line);
    free(err_cur);
    free(err_nxt);
    return 0;
}

/* Optimized read_rgb_page (mirrors build/rastertofoo.c) */
typedef struct {
    unsigned char *line;
    size_t line_cap;
    int16_t *err_cur;
    int16_t *err_nxt;
    size_t err_cap;
} rgb_bufs_t;

static void free_rgb_bufs(rgb_bufs_t *b)
{
    free(b->line);
    free(b->err_cur);
    free(b->err_nxt);
    b->line = NULL;
    b->err_cur = NULL;
    b->err_nxt = NULL;
    b->line_cap = 0;
    b->err_cap = 0;
}

#define DITHER_CH(raw, p, acc, step) do { \
    int _raw = (raw); \
    if (_raw) { \
        if (_raw == 255) { \
            (acc) |= mask; \
        } else { \
            int _val = _raw + ec[p]; \
            int _bit = _val >= 128; \
            if (_bit) \
                (acc) |= mask; \
            int _e = _val - (_bit ? 255 : 0); \
            ec[(step) + (p)] += (int16_t)((_e * 7) / 16); \
            en[(step) + (p)] += (int16_t)(_e / 16); \
            en[p]            += (int16_t)((_e * 5) / 16); \
            en[-(step) + (p)] += (int16_t)((_e * 3) / 16); \
        } \
    } \
} while (0)

static int read_rgb_page_opt(mock_raster_t *r, const mock_header_t *h, unsigned char **planes,
                             unsigned w, unsigned rows, rgb_bufs_t *bufs)
{
    size_t bpl = (w + 7) / 8;
    unsigned x0 = (unsigned)(h->cupsImagingBBox[0] * h->HWResolution[0] / 72 + 0.5);
    unsigned y0 = (unsigned)((h->cupsPageSize[1] - h->cupsImagingBBox[3]) * h->HWResolution[1] / 72 + 0.5);
    unsigned cw = h->cupsWidth;
    unsigned active_w = x0 < w ? (cw < w - x0 ? cw : w - x0) : 0;
    size_t line_need = h->cupsBytesPerLine;
    size_t err_need = active_w ? (size_t)(active_w + 2) * 4 : 0;

    if (line_need > bufs->line_cap) {
        unsigned char *p = realloc(bufs->line, line_need);
        if (!p)
            return -1;
        bufs->line = p;
        bufs->line_cap = line_need;
    }
    if (err_need > bufs->err_cap) {
        int16_t *ec = realloc(bufs->err_cur, err_need * sizeof(int16_t));
        if (!ec)
            return -1;
        bufs->err_cur = ec;
        int16_t *en = realloc(bufs->err_nxt, err_need * sizeof(int16_t));
        if (!en)
            return -1;
        bufs->err_nxt = en;
        bufs->err_cap = err_need;
    }

    unsigned char *line = bufs->line;
    int16_t *err_cur = bufs->err_cur;
    int16_t *err_nxt = bufs->err_nxt;
    if (err_need)
        memset(err_cur, 0, err_need * sizeof(int16_t));

    for (int p = 0; p < 4; p++)
        memset(planes[p], 0, bpl * rows);

    for (unsigned y = 0; y < h->cupsHeight; y++) {
        if (mock_read_pixels(r, line, h->cupsBytesPerLine) != h->cupsBytesPerLine)
            return -1;
        if (!active_w || y + y0 >= rows)
            continue;

        size_t row_off = (size_t)(y + y0) * bpl;
        unsigned char *restrict p0 = planes[0] + row_off;
        unsigned char *restrict p1 = planes[1] + row_off;
        unsigned char *restrict p2 = planes[2] + row_off;
        unsigned char *restrict p3 = planes[3] + row_off;
        unsigned char acc0 = 0, acc1 = 0, acc2 = 0, acc3 = 0;

        memset(err_nxt, 0, err_need * sizeof(int16_t));

        if (!(y & 1)) {
            size_t byte_idx = x0 >> 3;
            unsigned char mask = (unsigned char)(0x80 >> (x0 & 7));
            const unsigned char *restrict rgb = line;
            int16_t *restrict ec = err_cur + 4;
            int16_t *restrict en = err_nxt + 4;

            for (unsigned i = 0; i < active_w; i++, rgb += 3, ec += 4, en += 4) {
                if ((rgb[0] & rgb[1] & rgb[2]) != 255) {
                    int c = 255 - rgb[0], m = 255 - rgb[1], yy = 255 - rgb[2];
                    int k = c < m ? (c < yy ? c : yy) : (m < yy ? m : yy);
                    DITHER_CH(c - k, 0, acc0, 4);
                    DITHER_CH(m - k, 1, acc1, 4);
                    DITHER_CH(yy - k, 2, acc2, 4);
                    DITHER_CH(k, 3, acc3, 4);
                }
                mask >>= 1;
                if (!mask) {
                    if (acc0 | acc1 | acc2 | acc3) {
                        if (acc0) { p0[byte_idx] = acc0; acc0 = 0; }
                        if (acc1) { p1[byte_idx] = acc1; acc1 = 0; }
                        if (acc2) { p2[byte_idx] = acc2; acc2 = 0; }
                        if (acc3) { p3[byte_idx] = acc3; acc3 = 0; }
                    }
                    byte_idx++;
                    mask = 0x80;
                }
            }
            if (acc0 | acc1 | acc2 | acc3) {
                if (acc0) p0[byte_idx] = acc0;
                if (acc1) p1[byte_idx] = acc1;
                if (acc2) p2[byte_idx] = acc2;
                if (acc3) p3[byte_idx] = acc3;
            }
        } else {
            unsigned end_px = x0 + active_w - 1;
            size_t byte_idx = end_px >> 3;
            unsigned char mask = (unsigned char)(0x80 >> (end_px & 7));
            const unsigned char *restrict rgb = line + (size_t)active_w * 3;
            int16_t *restrict ec = err_cur + (size_t)active_w * 4;
            int16_t *restrict en = err_nxt + (size_t)active_w * 4;

            for (unsigned i = 0; i < active_w; i++, ec -= 4, en -= 4) {
                rgb -= 3;
                if ((rgb[0] & rgb[1] & rgb[2]) != 255) {
                    int c = 255 - rgb[0], m = 255 - rgb[1], yy = 255 - rgb[2];
                    int k = c < m ? (c < yy ? c : yy) : (m < yy ? m : yy);
                    DITHER_CH(c - k, 0, acc0, -4);
                    DITHER_CH(m - k, 1, acc1, -4);
                    DITHER_CH(yy - k, 2, acc2, -4);
                    DITHER_CH(k, 3, acc3, -4);
                }
                mask = (unsigned char)(mask << 1);
                if (!mask) {
                    if (acc0 | acc1 | acc2 | acc3) {
                        if (acc0) { p0[byte_idx] = acc0; acc0 = 0; }
                        if (acc1) { p1[byte_idx] = acc1; acc1 = 0; }
                        if (acc2) { p2[byte_idx] = acc2; acc2 = 0; }
                        if (acc3) { p3[byte_idx] = acc3; acc3 = 0; }
                    }
                    byte_idx--;
                    mask = 0x01;
                }
            }
            if (acc0 | acc1 | acc2 | acc3) {
                if (acc0) p0[byte_idx] = acc0;
                if (acc1) p1[byte_idx] = acc1;
                if (acc2) p2[byte_idx] = acc2;
                if (acc3) p3[byte_idx] = acc3;
            }
        }
        int16_t *tmp = err_cur;
        err_cur = err_nxt;
        err_nxt = tmp;
    }
    return 0;
}
#undef DITHER_CH

enum pattern_kind {
    PAT_DENSE_COLOR,
    PAT_WHITE_95,
    PAT_SOLID_PRIMARIES
};

static uint32_t xorshift32(uint32_t *state)
{
    uint32_t x = *state;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    *state = x;
    return x;
}

static unsigned char *make_raster_data(unsigned cw, unsigned ch, unsigned bpl_in,
                                       enum pattern_kind pat, uint32_t seed)
{
    size_t total = (size_t)bpl_in * ch;
    unsigned char *data = malloc(total);
    if (!data) {
        fprintf(stderr, "out of memory allocating %zu bytes\n", total);
        exit(1);
    }
    memset(data, 0xAA, total);
    uint32_t rng = seed ? seed : 1;

    for (unsigned y = 0; y < ch; y++) {
        unsigned char *row = data + (size_t)y * bpl_in;
        for (unsigned x = 0; x < cw; x++) {
            unsigned char r, g, b;
            if (pat == PAT_DENSE_COLOR) {
                uint32_t v = xorshift32(&rng);
                r = (unsigned char)(v & 0xFF);
                g = (unsigned char)((v >> 8) & 0xFF);
                b = (unsigned char)((v >> 16) & 0xFF);
            } else if (pat == PAT_WHITE_95) {
                uint32_t v = xorshift32(&rng);
                if ((v % 100) < 95) {
                    r = g = b = 255;
                } else {
                    v = xorshift32(&rng);
                    if ((v & 3) == 0) {
                        r = g = b = 0; /* black text */
                    } else {
                        r = (unsigned char)(v & 0xFF);
                        g = (unsigned char)((v >> 8) & 0xFF);
                        b = (unsigned char)((v >> 16) & 0xFF);
                    }
                }
            } else {
                /* Solid primaries & extremes: W, K, C, M, Y, R, G, B, near-255, near-0 */
                static const unsigned char palette[][3] = {
                    {255, 255, 255}, {0, 0, 0},       {0, 255, 255},   {255, 0, 255},
                    {255, 255, 0},   {255, 0, 0},     {0, 255, 0},     {0, 0, 255},
                    {1, 1, 1},       {254, 254, 254}, {0, 128, 255},   {255, 128, 0},
                };
                unsigned idx = (x / 3 + y * 5) % (sizeof(palette) / sizeof(palette[0]));
                r = palette[idx][0];
                g = palette[idx][1];
                b = palette[idx][2];
            }
            row[(size_t)x * 3 + 0] = r;
            row[(size_t)x * 3 + 1] = g;
            row[(size_t)x * 3 + 2] = b;
        }
    }
    return data;
}

static mock_header_t make_header(unsigned cw, unsigned ch, unsigned bpl_in,
                                 unsigned x0, unsigned y0)
{
    mock_header_t h;
    memset(&h, 0, sizeof(h));
    h.cupsWidth = cw;
    h.cupsHeight = ch;
    h.cupsBytesPerLine = bpl_in;
    h.HWResolution[0] = 72;
    h.HWResolution[1] = 72;
    h.cupsPageSize[0] = (float)(x0 + cw + 64);
    h.cupsPageSize[1] = (float)(y0 + ch + 64);
    h.cupsImagingBBox[0] = (float)x0;
    h.cupsImagingBBox[1] = 0.0f;
    h.cupsImagingBBox[2] = (float)(x0 + cw);
    h.cupsImagingBBox[3] = h.cupsPageSize[1] - (float)y0;
    return h;
}

static void verify_case(const char *name, unsigned w, unsigned rows,
                        unsigned cw, unsigned ch, unsigned bpl_in,
                        unsigned x0, unsigned y0,
                        enum pattern_kind pat, uint32_t seed,
                        rgb_bufs_t *shared_bufs)
{
    size_t bpl = (w + 7) / 8;
    size_t plane_bytes = bpl * rows;
    unsigned char *ref[4], *opt[4];
    for (int p = 0; p < 4; p++) {
        ref[p] = malloc(plane_bytes ? plane_bytes : 1);
        opt[p] = malloc(plane_bytes ? plane_bytes : 1);
        if (!ref[p] || !opt[p]) {
            fprintf(stderr, "OOM in %s\n", name);
            exit(1);
        }
        /* Pre-fill with non-zero garbage to verify planes are always cleared */
        memset(ref[p], 0x5A, plane_bytes);
        memset(opt[p], 0xA5, plane_bytes);
    }

    unsigned char *data = make_raster_data(cw, ch, bpl_in, pat, seed);
    mock_header_t h = make_header(cw, ch, bpl_in, x0, y0);
    mock_raster_t r_ref = { data, (size_t)bpl_in * ch, 0, 0 };
    mock_raster_t r_opt = { data, (size_t)bpl_in * ch, 0, 0 };

    int rc_ref = read_rgb_page_baseline(&r_ref, &h, ref, w, rows);
    int rc_opt = read_rgb_page_opt(&r_opt, &h, opt, w, rows, shared_bufs);

    if (rc_ref != 0 || rc_opt != 0) {
        fprintf(stderr, "FAIL [%s]: rc_ref=%d rc_opt=%d\n", name, rc_ref, rc_opt);
        exit(1);
    }
    if (r_ref.lines_read != ch || r_opt.lines_read != ch) {
        fprintf(stderr, "FAIL [%s]: lines_read ref=%u opt=%u expected=%u\n",
                name, r_ref.lines_read, r_opt.lines_read, ch);
        exit(1);
    }
    for (int p = 0; p < 4; p++) {
        if (memcmp(ref[p], opt[p], plane_bytes) != 0) {
            for (size_t i = 0; i < plane_bytes; i++) {
                if (ref[p][i] != opt[p][i]) {
                    fprintf(stderr, "FAIL [%s]: plane %d mismatch at byte %zu (row %zu col_byte %zu): ref=0x%02x opt=0x%02x\n",
                            name, p, i, i / bpl, i % bpl, ref[p][i], opt[p][i]);
                    break;
                }
            }
            exit(1);
        }
    }

    free(data);
    for (int p = 0; p < 4; p++) {
        free(ref[p]);
        free(opt[p]);
    }
}

static double now_sec(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec * 1e-9;
}

static void run_benchmark(const char *label, unsigned w, unsigned rows,
                          enum pattern_kind pat, uint32_t seed)
{
    unsigned x0 = 100, y0 = 100;
    unsigned cw = w - 200;
    unsigned ch = rows - 200;
    unsigned bpl_in = cw * 3;
    size_t bpl = (w + 7) / 8;
    size_t plane_bytes = bpl * rows;

    unsigned char *ref[4], *opt[4];
    for (int p = 0; p < 4; p++) {
        ref[p] = malloc(plane_bytes);
        opt[p] = malloc(plane_bytes);
        if (!ref[p] || !opt[p]) {
            fprintf(stderr, "OOM in benchmark %s\n", label);
            exit(1);
        }
    }

    unsigned char *data = make_raster_data(cw, ch, bpl_in, pat, seed);
    mock_header_t h = make_header(cw, ch, bpl_in, x0, y0);
    rgb_bufs_t bufs = {0};

    double base_times[3], opt_times[3];
    for (int run = 0; run < 3; run++) {
        mock_raster_t r_ref = { data, (size_t)bpl_in * ch, 0, 0 };
        double t0 = now_sec();
        if (read_rgb_page_baseline(&r_ref, &h, ref, w, rows) != 0)
            exit(1);
        base_times[run] = now_sec() - t0;

        mock_raster_t r_opt = { data, (size_t)bpl_in * ch, 0, 0 };
        double t1 = now_sec();
        if (read_rgb_page_opt(&r_opt, &h, opt, w, rows, &bufs) != 0)
            exit(1);
        opt_times[run] = now_sec() - t1;

        for (int p = 0; p < 4; p++) {
            if (memcmp(ref[p], opt[p], plane_bytes) != 0) {
                fprintf(stderr, "BENCH MISMATCH [%s] run %d plane %d\n", label, run, p);
                exit(1);
            }
        }
    }

    double base_avg = (base_times[0] + base_times[1] + base_times[2]) / 3.0;
    double opt_avg = (opt_times[0] + opt_times[1] + opt_times[2]) / 3.0;
    printf("%-28s | baseline: %.3fs (%.3f, %.3f, %.3f) | opt: %.3fs (%.3f, %.3f, %.3f) | speedup: %.2fx\n",
           label,
           base_avg, base_times[0], base_times[1], base_times[2],
           opt_avg, opt_times[0], opt_times[1], opt_times[2],
           base_avg / opt_avg);

    free_rgb_bufs(&bufs);
    free(data);
    for (int p = 0; p < 4; p++) {
        free(ref[p]);
        free(opt[p]);
    }
}

int main(int argc, char **argv)
{
    int do_bench = (argc > 1 && strcmp(argv[1], "--bench") == 0);
    rgb_bufs_t shared = {0};

    /* 1. Patterns: dense color, 95% white, solid primaries */
    verify_case("dense_aligned",      256, 64, 240, 60, 240 * 3, 8,  2, PAT_DENSE_COLOR,     101, &shared);
    verify_case("white95_aligned",    256, 64, 240, 60, 240 * 3, 8,  2, PAT_WHITE_95,        102, &shared);
    verify_case("primaries_aligned",  256, 64, 240, 60, 240 * 3, 8,  2, PAT_SOLID_PRIMARIES, 103, &shared);

    /* 2. Odd and even widths, including narrow edge widths */
    static const unsigned widths[] = { 1, 2, 3, 7, 8, 9, 15, 16, 17, 31, 32, 33, 63, 64, 65, 127, 128, 129 };
    for (size_t i = 0; i < sizeof(widths) / sizeof(widths[0]); i++) {
        unsigned cw = widths[i];
        char name[64];
        snprintf(name, sizeof(name), "width_%u_x0_0", cw);
        verify_case(name, cw + 16, 17, cw, 17, cw * 3, 0, 0, PAT_DENSE_COLOR, 200 + (uint32_t)i, &shared);
        snprintf(name, sizeof(name), "width_%u_x0_3", cw);
        verify_case(name, cw + 16, 18, cw, 18, cw * 3 + 5, 3, 1, PAT_DENSE_COLOR, 300 + (uint32_t)i, &shared);
        snprintf(name, sizeof(name), "width_%u_x0_7_prim", cw);
        verify_case(name, cw + 16, 15, cw, 15, cw * 3, 7, 0, PAT_SOLID_PRIMARIES, 400 + (uint32_t)i, &shared);
    }

    /* 3. Non-byte-aligned x0 (all bit offsets 1..7 and >8) */
    for (unsigned x0 = 1; x0 <= 13; x0++) {
        char name[64];
        snprintf(name, sizeof(name), "unaligned_x0_%u_dense", x0);
        verify_case(name, 200, 31, 173, 31, 173 * 3, x0, 3, PAT_DENSE_COLOR, 500 + x0, &shared);
        snprintf(name, sizeof(name), "unaligned_x0_%u_white95", x0);
        verify_case(name, 200, 32, 173, 32, 173 * 3, x0, 2, PAT_WHITE_95, 600 + x0, &shared);
    }

    /* 4. Clipped rows: x0 + cw > w, x0 >= w, y + y0 >= rows */
    verify_case("clip_right_aligned",   128, 40, 200, 40, 200 * 3, 16,  0, PAT_DENSE_COLOR,     701, &shared);
    verify_case("clip_right_unaligned", 125, 41, 200, 41, 200 * 3, 13,  1, PAT_DENSE_COLOR,     702, &shared);
    verify_case("clip_right_1px",       100, 20,  50, 20,  50 * 3, 99,  0, PAT_DENSE_COLOR,     703, &shared);
    verify_case("clip_all_x0_eq_w",     100, 20,  50, 20,  50 * 3, 100, 0, PAT_DENSE_COLOR,     704, &shared);
    verify_case("clip_all_x0_gt_w",     100, 20,  50, 20,  50 * 3, 150, 0, PAT_DENSE_COLOR,     705, &shared);
    verify_case("clip_bottom",          128, 20, 100, 45, 100 * 3, 5,   5, PAT_DENSE_COLOR,     706, &shared);
    verify_case("clip_all_y0_ge_rows",  128, 20, 100, 15, 100 * 3, 5,  20, PAT_DENSE_COLOR,     707, &shared);

    /* 5. Multi-page job with varying widths reusing shared rgb_bufs_t */
    rgb_bufs_t multipage = {0};
    verify_case("mp_page1_narrow",      300, 30,  77, 25,  77 * 3, 5,   1, PAT_DENSE_COLOR,     801, &multipage);
    verify_case("mp_page2_wide",        600, 30, 555, 29, 555 * 3, 11,  0, PAT_DENSE_COLOR,     802, &multipage);
    verify_case("mp_page3_clipped_all", 300, 30, 100, 10, 100 * 3, 300, 0, PAT_DENSE_COLOR,     803, &multipage);
    verify_case("mp_page4_shrink",      300, 30, 113, 27, 113 * 3, 3,   2, PAT_SOLID_PRIMARIES, 804, &multipage);
    verify_case("mp_page5_grow_more",   900, 30, 887, 26, 887 * 3, 7,   1, PAT_WHITE_95,        805, &multipage);
    free_rgb_bufs(&multipage);
    free_rgb_bufs(&shared);

    printf("ALL BIT-IDENTITY TESTS PASSED\n");

    if (do_bench) {
        printf("\nBenchmarks (3 runs each, bit-identity verified every run):\n");
        run_benchmark("600dpi dense (4920x6406)",    4920, 6406, PAT_DENSE_COLOR, 1001);
        run_benchmark("600dpi 95%-white (4920x6406)",4920, 6406, PAT_WHITE_95,    1002);
        run_benchmark("1200x600 dense (9840x6406)",  9840, 6406, PAT_DENSE_COLOR, 1003);
        run_benchmark("1200x600 95%-white (9840x6406)", 9840, 6406, PAT_WHITE_95, 1004);
    }
    return 0;
}
