// SPDX-License-Identifier: Apache-2.0
/*
 * HBPL version 1 encoder and job framing.
 */
#include "hbpl.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* ------------------------------------------------------------------------ */
/* Byte buffer                                                               */

void hbpl_buf_free(hbpl_buf *b)
{
    if (!b)
        return;
    free(b->data);
    b->data = NULL;
    b->len = b->cap = 0;
}

static int buf_reserve(hbpl_buf *b, size_t extra)
{
    if (extra > SIZE_MAX - b->len)
        return -1;
    size_t need = b->len + extra;
    if (need <= b->cap)
        return 0;
    size_t cap = b->cap ? b->cap : 256;
    while (cap < need) {
        if (cap > SIZE_MAX / 2) {
            cap = need;
            break;
        }
        cap *= 2;
    }
    uint8_t *p = realloc(b->data, cap);
    if (!p)
        return -1;
    b->data = p;
    b->cap = cap;
    return 0;
}

int hbpl_buf_append(hbpl_buf *b, const void *src, size_t n)
{
    if (!b)
        return -1;
    if (n == 0)
        return 0;
    if (buf_reserve(b, n) < 0)
        return -1;
    memcpy(b->data + b->len, src, n);
    b->len += n;
    return 0;
}

static int buf_byte(hbpl_buf *b, uint8_t v)
{
    return hbpl_buf_append(b, &v, 1);
}

static int buf_str(hbpl_buf *b, const char *s)
{
    return hbpl_buf_append(b, s, strlen(s));
}

/* ------------------------------------------------------------------------ */
/* MSB-first bit writer                                                      */

typedef struct {
    hbpl_buf buf;
    uint32_t acc;   /* pending bits, right-aligned */
    int nacc;       /* number of pending bits (< 8 between calls) */
    int err;
} bitw;

/* Append the low n bits of v (n <= 24), most significant first. */
static inline void bw_put(bitw *w, uint32_t v, int n)
{
    if (n <= 0)
        return;
    w->acc = (w->acc << n) | (v & ((1u << n) - 1u));
    w->nacc += n;
    while (w->nacc >= 8) {
        w->nacc -= 8;
        uint8_t byte = (uint8_t)(w->acc >> w->nacc);
        if (!w->err) {
            if (w->buf.len < w->buf.cap) {
                w->buf.data[w->buf.len++] = byte;
            } else if (buf_reserve(&w->buf, 1) == 0) {
                w->buf.data[w->buf.len++] = byte;
            } else {
                w->err = 1;
            }
        }
    }
    w->acc &= (1u << w->nacc) - 1u;
}

/* Pad with 1 bits to a byte boundary (section 7.5). */
static void bw_finish(bitw *w)
{
    if (w->nacc > 0)
        bw_put(w, 0xFFu, 8 - w->nacc);
}

/* ------------------------------------------------------------------------ */
/* Code tables (section 7)                                                   */

/* Token codes, indexed [table][token]: {bits, length}. */
static const struct { uint8_t bits, len; } token_code[2][7] = {
    { {0x00, 1}, {0x06, 3}, {0x1C, 5}, {0x1D, 5}, {0x1E, 5}, {0x02, 2}, {0x3E, 6} },
    { {0x02, 2}, {0x06, 3}, {0x1C, 5}, {0x1D, 5}, {0x1E, 5}, {0x00, 1}, {0x3E, 6} },
};

static void put_token(bitw *w, int table, int token)
{
    bw_put(w, token_code[table][token].bits, token_code[table][token].len);
}

/* Run length groups following the `111` prefix: base and extra-bit count. */
static const struct { uint16_t base; uint8_t extra; } run_group[8] = {
    {26, 3}, {34, 3}, {42, 3}, {50, 4}, {66, 5}, {98, 6}, {162, 9}, {674, 14},
};

static void put_run_length(bitw *w, uint32_t n)
{
    if (n == 1) {
        bw_put(w, 0x0, 2);
    } else if (n <= 3) {
        bw_put(w, 0x2 | (n - 2), 3);              /* 010, 011 */
    } else if (n <= 5) {
        bw_put(w, 0x4, 3);
        bw_put(w, n - 4, 1);
    } else if (n <= 9) {
        bw_put(w, 0x5, 3);
        bw_put(w, n - 6, 2);
    } else if (n <= 25) {
        bw_put(w, 0x6, 3);
        bw_put(w, n - 10, 4);
    } else {
        int g = 7;
        while (g > 0 && n < run_group[g].base)
            g--;
        bw_put(w, 0x7, 3);
        bw_put(w, (uint32_t)g, 3);
        bw_put(w, n - run_group[g].base, run_group[g].extra);
    }
}

/* Difference codes indexed by (uint8_t)d for d in -128..127 (section 7.3). */
static const struct { uint16_t bits; uint8_t len; } diff_code[256] = {
    {0x000,  3}, {0x001,  3}, {0x00C,  5}, {0x00D,  5}, {0x020,  6}, {0x021,  6}, {0x022,  6}, {0x023,  6},
    {0x050,  7}, {0x051,  7}, {0x052,  7}, {0x053,  7}, {0x054,  7}, {0x055,  7}, {0x056,  7}, {0x057,  7},
    {0x180,  9}, {0x181,  9}, {0x182,  9}, {0x183,  9}, {0x184,  9}, {0x185,  9}, {0x186,  9}, {0x187,  9},
    {0x188,  9}, {0x189,  9}, {0x18A,  9}, {0x18B,  9}, {0x18C,  9}, {0x18D,  9}, {0x18E,  9}, {0x18F,  9},
    {0x190,  9}, {0x191,  9}, {0x192,  9}, {0x193,  9}, {0x194,  9}, {0x195,  9}, {0x196,  9}, {0x197,  9},
    {0x198,  9}, {0x199,  9}, {0x19A,  9}, {0x19B,  9}, {0x19C,  9}, {0x19D,  9}, {0x19E,  9}, {0x19F,  9},
    {0x380, 10}, {0x381, 10}, {0x382, 10}, {0x383, 10}, {0x384, 10}, {0x385, 10}, {0x386, 10}, {0x387, 10},
    {0x388, 10}, {0x389, 10}, {0x38A, 10}, {0x38B, 10}, {0x38C, 10}, {0x38D, 10}, {0x38E, 10}, {0x38F, 10},
    {0x390, 10}, {0x391, 10}, {0x392, 10}, {0x393, 10}, {0x394, 10}, {0x395, 10}, {0x396, 10}, {0x397, 10},
    {0x398, 10}, {0x399, 10}, {0x39A, 10}, {0x39B, 10}, {0x39C, 10}, {0x39D, 10}, {0x39E, 10}, {0x39F, 10},
    {0x780, 11}, {0x781, 11}, {0x782, 11}, {0x783, 11}, {0x784, 11}, {0x785, 11}, {0x786, 11}, {0x787, 11},
    {0x788, 11}, {0x789, 11}, {0x78A, 11}, {0x78B, 11}, {0x78C, 11}, {0x78D, 11}, {0x78E, 11}, {0x78F, 11},
    {0x790, 11}, {0x791, 11}, {0x792, 11}, {0x793, 11}, {0x794, 11}, {0x795, 11}, {0x796, 11}, {0x797, 11},
    {0x798, 11}, {0x799, 11}, {0x79A, 11}, {0x79B, 11}, {0x79C, 11}, {0x79D, 11}, {0x79E, 11}, {0x79F, 11},
    {0x7A0, 11}, {0x7A1, 11}, {0x7A2, 11}, {0x7A3, 11}, {0x7A4, 11}, {0x7A5, 11}, {0x7A6, 11}, {0x7A7, 11},
    {0x7A8, 11}, {0x7A9, 11}, {0x7AA, 11}, {0x7AB, 11}, {0x7AC, 11}, {0x7AD, 11}, {0x7AE, 11}, {0x7AF, 11},
    {0x7F0, 11}, {0x7EF, 11}, {0x7EE, 11}, {0x7ED, 11}, {0x7EC, 11}, {0x7EB, 11}, {0x7EA, 11}, {0x7E9, 11},
    {0x7E8, 11}, {0x7E7, 11}, {0x7E6, 11}, {0x7E5, 11}, {0x7E4, 11}, {0x7E3, 11}, {0x7E2, 11}, {0x7E1, 11},
    {0x7E0, 11}, {0x7DF, 11}, {0x7DE, 11}, {0x7DD, 11}, {0x7DC, 11}, {0x7DB, 11}, {0x7DA, 11}, {0x7D9, 11},
    {0x7D8, 11}, {0x7D7, 11}, {0x7D6, 11}, {0x7D5, 11}, {0x7D4, 11}, {0x7D3, 11}, {0x7D2, 11}, {0x7D1, 11},
    {0x7D0, 11}, {0x7CF, 11}, {0x7CE, 11}, {0x7CD, 11}, {0x7CC, 11}, {0x7CB, 11}, {0x7CA, 11}, {0x7C9, 11},
    {0x7C8, 11}, {0x7C7, 11}, {0x7C6, 11}, {0x7C5, 11}, {0x7C4, 11}, {0x7C3, 11}, {0x7C2, 11}, {0x7C1, 11},
    {0x7C0, 11}, {0x3BF, 10}, {0x3BE, 10}, {0x3BD, 10}, {0x3BC, 10}, {0x3BB, 10}, {0x3BA, 10}, {0x3B9, 10},
    {0x3B8, 10}, {0x3B7, 10}, {0x3B6, 10}, {0x3B5, 10}, {0x3B4, 10}, {0x3B3, 10}, {0x3B2, 10}, {0x3B1, 10},
    {0x3B0, 10}, {0x3AF, 10}, {0x3AE, 10}, {0x3AD, 10}, {0x3AC, 10}, {0x3AB, 10}, {0x3AA, 10}, {0x3A9, 10},
    {0x3A8, 10}, {0x3A7, 10}, {0x3A6, 10}, {0x3A5, 10}, {0x3A4, 10}, {0x3A3, 10}, {0x3A2, 10}, {0x3A1, 10},
    {0x3A0, 10}, {0x1BF,  9}, {0x1BE,  9}, {0x1BD,  9}, {0x1BC,  9}, {0x1BB,  9}, {0x1BA,  9}, {0x1B9,  9},
    {0x1B8,  9}, {0x1B7,  9}, {0x1B6,  9}, {0x1B5,  9}, {0x1B4,  9}, {0x1B3,  9}, {0x1B2,  9}, {0x1B1,  9},
    {0x1B0,  9}, {0x1AF,  9}, {0x1AE,  9}, {0x1AD,  9}, {0x1AC,  9}, {0x1AB,  9}, {0x1AA,  9}, {0x1A9,  9},
    {0x1A8,  9}, {0x1A7,  9}, {0x1A6,  9}, {0x1A5,  9}, {0x1A4,  9}, {0x1A3,  9}, {0x1A2,  9}, {0x1A1,  9},
    {0x1A0,  9}, {0x05F,  7}, {0x05E,  7}, {0x05D,  7}, {0x05C,  7}, {0x05B,  7}, {0x05A,  7}, {0x059,  7},
    {0x058,  7}, {0x027,  6}, {0x026,  6}, {0x025,  6}, {0x024,  6}, {0x00F,  5}, {0x00E,  5}, {0x002,  3},
};

/* Difference d in -128..127 (section 7.3), passed as (uint8_t)d. */
static inline void put_diff(bitw *w, uint8_t delta)
{
    bw_put(w, diff_code[delta].bits, diff_code[delta].len);
}

/* ------------------------------------------------------------------------ */
/* Page encoder (section 8)                                                  */

/* Number of consecutive pixels starting at p equal to pixel p + off, at most max. */
static long run_equal(const uint8_t *img, int bpp, long p, long off, long max)
{
    long n = 0;
    if (bpp == 1) {
        const uint8_t *a = img + p, *b = img + p + off;
        while (n < max && a[n] == b[n])
            n++;
    } else {
        const uint8_t *a = img + 4 * p, *b = img + 4 * (p + off);
        while (n < max) {
            uint32_t x, y;
            memcpy(&x, a + 4 * n, 4);
            memcpy(&y, b + 4 * n, 4);
            if (x != y)
                break;
            n++;
        }
    }
    return n;
}

static void put_le32(uint8_t *p, uint32_t v)
{
    p[0] = (uint8_t)v;
    p[1] = (uint8_t)(v >> 8);
    p[2] = (uint8_t)(v >> 16);
    p[3] = (uint8_t)(v >> 24);
}

int hbpl_encode_page(const uint8_t *pixels, int stride, int height, int color,
                     int profile, hbpl_buf *out)
{
    if (!pixels || !out || stride < 16 || stride % 8 != 0 || height < 1)
        return -1;
    if (profile != HBPL_PROFILE_PORTABLE && profile != HBPL_PROFILE_REFERENCE)
        return -1;

    const long W = stride;
    const long N = (long)stride * height;
    if (N / stride != height || (uint64_t)N > UINT32_MAX)
        return -1;
    const int bpp = color ? 4 : 1;
    const int nch = bpp;
    const uint8_t guard = color ? 0xFF : 0x00;
    const long pre = W + 1;    /* guard pixels before pixel 0 (linear model) */

    uint8_t *work = malloc((size_t)(pre + N) * (size_t)bpp);
    if (!work)
        return -1;
    memset(work, guard, (size_t)pre * (size_t)bpp);
    uint8_t *img = work + pre * bpp;
    memcpy(img, pixels, (size_t)N * (size_t)bpp);

    /* 8.1: overwrite column 0. */
    for (long y = 0; y < height; y++) {
        uint8_t v;
        if (!color || profile == HBPL_PROFILE_PORTABLE || y == 0)
            v = 0xFF;
        else
            v = 0x00;
        memset(img + y * W * bpp, v, (size_t)bpp);
    }

    /* 6.2 neighbour offsets in the linear model. */
    const long off[5] = { -1, -W, -W - 1, -W + 1, color ? -W + 2 : -8 };

    /* 8.2 forbidden column ranges; lo < 0 means no restriction. */
    long lo[5], hi[5];
    if (profile == HBPL_PROFILE_REFERENCE && !color) {
        for (int k = 0; k < 5; k++)
            lo[k] = hi[k] = 0;
        lo[1] = hi[1] = -1;
    } else {
        long first = profile == HBPL_PROFILE_REFERENCE ? 1 : 0;
        lo[0] = first;   hi[0] = 1;
        lo[1] = -1;      hi[1] = -1;
        lo[2] = first;   hi[2] = 1;
        lo[3] = W - 1;   hi[3] = W - 1;
        if (color) {
            lo[4] = W - 2; hi[4] = W - 1;
        } else {
            lo[4] = 0;     hi[4] = 8;
        }
    }

    bitw tok = {0}, diff[4] = {{0}};
    int rotor[5] = { 0, 1, 2, 3, 4 };
    int bit = 0, table = 0;
    long stat = 0;
    long p = 0, col = 0;
    int rc = 0;

    while (p < N) {
        const long limit = (N - p) < HBPL_MAX_RUN ? (N - p) : HBPL_MAX_RUN;
        const long to_row_end = W - col;

        int best = -1;
        long best_key = 0, best_lim = 0;
        for (int s = 0; s < 5; s++) {
            int k = rotor[s];
            long lim = limit;
            if (lo[k] >= 0) {
                if (lo[k] <= col && col <= hi[k]) {
                    lim = 0;
                } else {
                    long d = lo[k] - col;
                    if (d < 0)
                        d += W;
                    if (d < lim)
                        lim = d;
                }
            }
            /* key = min(run, W - col): only scan as far as the key can matter. */
            long cap = lim < to_row_end ? lim : to_row_end;
            if (cap <= best_key)
                continue;
            long key = run_equal(img, bpp, p, off[k], cap);
            if (key > best_key) {
                best = s;
                best_key = key;
                best_lim = lim;
                if (best_key == to_row_end)
                    break;
            }
        }

        if (best < 0) {
            /* Literal pixel. */
            put_token(&tok, table, 5);
            const uint8_t *cur = img + p * bpp, *left = img + (p - 1) * bpp;
            for (int c = 0; c < nch; c++)
                put_diff(&diff[c], (uint8_t)(cur[c] - left[c]));
            bit = 0;
            stat--;
            p++;
            if (++col == W)
                col = 0;
            continue;
        }

        /* Run: the length is not capped by the key. */
        long n = best_key;
        if (n == to_row_end && best_lim > n)
            n += run_equal(img, bpp, p + n, off[rotor[best]], best_lim - n);

        if (best > 0) {
            int k = rotor[best];
            for (int s = best; s > 0; s--)
                rotor[s] = rotor[s - 1];
            rotor[0] = k;
        }
        if (col == 0 || n > to_row_end) {
            if ((stat > 8 || stat < -8) && ((stat < 0) != (table == 1))) {
                put_token(&tok, table, 6);
                table ^= 1;
            }
            stat = 0;
        }
        if (best == bit)
            stat++;
        if (best < bit) {   /* cannot happen; see 8.4 */
            rc = -1;
            break;
        }
        put_token(&tok, table, best - bit);
        put_run_length(&tok, (uint32_t)n);
        bit = n < HBPL_MAX_RUN ? 1 : 0;
        p += n;
        col += n;
        if (col >= W) {
            col -= W;
            if (col >= W)
                col %= W;
        }
    }

    free(work);

    /* 7.5: terminate streams. */
    bw_finish(&tok);
    if (buf_byte(&tok.buf, 0xFF) < 0)
        tok.err = 1;
    for (int c = 0; c < nch; c++)
        bw_finish(&diff[c]);

    int err = tok.err;
    for (int c = 0; c < nch; c++)
        err |= diff[c].err;

    if (rc == 0 && !err) {
        uint8_t hdr[48] = {0};
        hdr[0] = 0x20;
        if (color) {
            hdr[4] = 0x00; hdr[5] = 0x01; hdr[6] = 0x01; hdr[7] = 0x40;
        } else {
            hdr[4] = 0x08; hdr[5] = 0x01; hdr[6] = 0x00; hdr[7] = 0x00;
        }
        hdr[8] = 0x10; hdr[9] = 0x32; hdr[10] = 0x04; hdr[11] = 0x00;
        hdr[12] = 0xA1; hdr[13] = 0x42;
        hdr[18] = 0xFF;
        put_le32(hdr + 32, (uint32_t)tok.buf.len);
        put_le32(hdr + 36, (uint32_t)diff[0].buf.len);
        if (color) {
            put_le32(hdr + 40, (uint32_t)diff[1].buf.len);
            put_le32(hdr + 44, (uint32_t)diff[2].buf.len);
        }
        out->len = 0;
        if (hbpl_buf_append(out, hdr, sizeof hdr) < 0 ||
            hbpl_buf_append(out, tok.buf.data, tok.buf.len) < 0)
            rc = -1;
        for (int c = 0; rc == 0 && c < nch; c++)
            if (hbpl_buf_append(out, diff[c].buf.data, diff[c].buf.len) < 0)
                rc = -1;
    } else {
        rc = -1;
    }

    hbpl_buf_free(&tok.buf);
    for (int c = 0; c < 4; c++)
        hbpl_buf_free(&diff[c].buf);
    return rc;
}

/* ------------------------------------------------------------------------ */
/* Job framing (sections 1-3)                                                */

/* Append s with double quotes and bytes below 0x20 removed. */
static int buf_clean(hbpl_buf *b, const char *s)
{
    if (!s)
        return 0;
    for (; *s; s++) {
        unsigned char c = (unsigned char)*s;
        if (c < 0x20 || c == '"')
            continue;
        if (buf_byte(b, c) < 0)
            return -1;
    }
    return 0;
}

static int buf_line(hbpl_buf *b, const char *s)
{
    return (buf_str(b, s) < 0 || buf_byte(b, '\n') < 0) ? -1 : 0;
}

static int buf_line_kv(hbpl_buf *b, const char *prefix, const char *value,
                       const char *suffix)
{
    if (buf_str(b, prefix) < 0 || buf_clean(b, value) < 0 || buf_str(b, suffix) < 0 ||
        buf_byte(b, '\n') < 0)
        return -1;
    return 0;
}

static int buf_fmt_line(hbpl_buf *b, const char *fmt, const char *a, int v)
{
    char line[160];
    int n = a ? snprintf(line, sizeof line, fmt, a) : snprintf(line, sizeof line, fmt, v);
    if (n < 0 || (size_t)n >= sizeof line)
        return -1;
    return buf_line(b, line);
}

int hbpl_append_job_header(hbpl_buf *out, const hbpl_job *job)
{
    if (!out || !job)
        return -1;
    static const char *const ajx[] = {
        "AJCL", "AJCM", "AJCH", "AJML", "AJMM", "AJMH",
        "AJYL", "AJYM", "AJYH", "AJKL", "AJKM", "AJKH",
    };
    static const char *const cal_color[] = {
        "TCPR", "GCPR", "ICPR", "TUCR", "GUCR", "IUCR",
        "TTRC", "GTRC", "ITRC", "TSCR", "GSCR", "ISCR",
    };
    static const char *const cal_mono[] = { "TTRC", "GTRC", "ITRC", "TSCR", "GSCR", "ISCR" };

    char date[16], tim[16];
    time_t t = job->time;
    struct tm *lt = localtime(&t);
    if (!lt)
        return -1;
    snprintf(date, sizeof date, "%02d/%02d/%04d", lt->tm_mon + 1, lt->tm_mday,
             lt->tm_year + 1900);
    snprintf(tim, sizeof tim, "%02d:%02d:%02d", lt->tm_hour, lt->tm_min, lt->tm_sec);

    const int duplex = job->manual_duplex;
    if (duplex < 0 || duplex > 2)
        return -1;
    const int copies = job->copies < 1 ? 1 : job->copies;
    const char *media = job->media ? job->media : "NORMAL";

    hbpl_buf *b = out;
    int e = 0;
    e |= buf_line(b, "\x1b%-12345X@PJL JOB MODE=PRINTER");
    e |= buf_line(b, "@PJL SET STRINGCODESET=UTF8");
    e |= buf_fmt_line(b, "@PJL COMMENT DATE=%s", date, 0);
    e |= buf_fmt_line(b, "@PJL COMMENT TIME=%s", tim, 0);
    e |= buf_line_kv(b, "@PJL COMMENT DNAME=", job->title, "");
    e |= buf_line_kv(b, "@PJL SET JOBATTR=\"@LUNA=", job->user, "\"");
    e |= buf_fmt_line(b, "@PJL SET COPIES=%d", NULL, copies);
    e |= buf_line(b, "@PJL SET QTY=1");
    e |= buf_line(b, "@PJL SET JOBATTR=\"@TRCH=OFF\"");
    if (duplex == 0) {
        e |= buf_line(b, "@PJL SET DUPLEX=OFF");
    } else {
        e |= buf_line(b, "@PJL SET DUPLEX=ON");
        e |= buf_line(b, duplex == 1 ? "@PJL SET BINDING=LONGEDGE"
                                     : "@PJL SET BINDING=SHORTEDGE");
    }
    for (size_t i = 0; i < sizeof ajx / sizeof ajx[0]; i++)
        e |= buf_fmt_line(b, "@PJL SET JOBATTR=\"@%s=3\"", ajx[i], 0);
    e |= buf_line(b, "@PJL SET JOBATTR=\"@APSP=OFF\"");
    e |= buf_line_kv(b, "@PJL SET JOBATTR=\"@MSIP=", media, "\"");
    e |= buf_line(b, job->color ? "@PJL SET RENDERMODE=COLOR" : "@PJL SET RENDERMODE=GRAYSCALE");
    e |= buf_line(b, job->economode ? "@PJL SET ECONOMODE=ON" : "@PJL SET ECONOMODE=OFF");
    e |= buf_line(b, "@PJL SET JOBATTR=\"@IREC=OFF\"");
    e |= buf_line(b, "@PJL SET JOBATTR=\"@TRAP=OFF\"");
    e |= buf_line(b, "@PJL SET RET=OFF");
    e |= buf_line(b, "@PJL SET JOBATTR=\"@TDFT=0\"");
    e |= buf_line(b, "@PJL SET JOBATTR=\"@GDFT=0\"");
    e |= buf_line(b, "@PJL SET JOBATTR=\"@IDFT=0\"");
    /* NLPP precedes JOAU/CNAM in every reference job (SPEC.md section 2 lists
     * it after them). */
    e |= buf_line(b, "@PJL SET JOBATTR=\"@NLPP=1\"");
    e |= buf_line_kv(b, "@PJL SET JOBATTR=\"@JOAU=", job->user, "\"");
    e |= buf_line_kv(b, "@PJL SET JOBATTR=\"@CNAM=", job->host, "\"");
    e |= buf_line(b, "@PJL SET OUTBIN=FACEDOWN");
    e |= buf_line(b, "@PJL SET JOBATTR=\"@PODR=NORMAL\"");
    e |= buf_line(b, "@PJL SET SLIPSHEET=OFF");
    e |= buf_line(b, job->long_edge_feed ? "@PJL SET PAPERDIRECTION=LEF"
                                         : "@PJL SET PAPERDIRECTION=SEF");
    e |= buf_line(b, "@PJL SET RESOLUTION=600");
    e |= buf_line(b, "@PJL SET BITSPERPIXEL=8");
    e |= buf_line(b, "@PJL SET JOBATTR=\"@DRDM=RASTER\"");
    if (job->color) {
        for (size_t i = 0; i < sizeof cal_color / sizeof cal_color[0]; i++)
            e |= buf_fmt_line(b, "@PJL SET JOBATTR=\"@%s=11\"", cal_color[i], 0);
    } else {
        for (size_t i = 0; i < sizeof cal_mono / sizeof cal_mono[0]; i++)
            e |= buf_fmt_line(b, "@PJL SET JOBATTR=\"@%s=33\"", cal_mono[i], 0);
        e |= buf_line(b, "@PJL SET JOBATTR=\"@PBLK=OFF\"");
    }
    e |= buf_line(b, "@PJL SET JOBATTR=\"@BANR=DEVICE\"");
    if (duplex == 0) {
        e |= buf_line(b, "@PJL SET IWAMANUALDUP=OFF");
    } else {
        e |= buf_line(b, "@PJL SET IWAMANUALDUP=ON");
        e |= buf_fmt_line(b, "@PJL SET IWASIDE2START=%d", NULL, job->side2_start);
    }
    e |= buf_line(b, job->jam_recovery ? "@PJL SET IWAJAMRECOVERY=ON"
                                       : "@PJL SET IWAJAMRECOVERY=AUTO");
    e |= buf_line(b, "@PJL ENTER LANGUAGE=HBPL");

    /* 3.2: job record A. */
    static const uint8_t rec_a[12] = {
        0x41, 0x81, 0xA1, 0x00, 0x82, 0xA2, 0x07, 0x00, 0x83, 0xA2, 0x01, 0x00,
    };
    e |= hbpl_buf_append(b, rec_a, sizeof rec_a);
    return e ? -1 : 0;
}

static int attr_a1(hbpl_buf *b, uint8_t id, uint8_t v)
{
    uint8_t r[3] = { id, 0xA1, v };
    return hbpl_buf_append(b, r, sizeof r);
}

static int attr_a4(hbpl_buf *b, uint8_t id, uint32_t v)
{
    uint8_t r[6] = { id, 0xA4 };
    put_le32(r + 2, v);
    return hbpl_buf_append(b, r, sizeof r);
}

static int attr_pair16(hbpl_buf *b, uint8_t id, uint8_t type, uint16_t x, uint16_t y)
{
    uint8_t r[6] = { id, type, (uint8_t)x, (uint8_t)(x >> 8), (uint8_t)y, (uint8_t)(y >> 8) };
    return hbpl_buf_append(b, r, sizeof r);
}

static int attr_c4(hbpl_buf *b, uint8_t id, uint32_t x, uint32_t y)
{
    uint8_t r[10] = { id, 0xC4 };
    put_le32(r + 2, x);
    put_le32(r + 6, y);
    return hbpl_buf_append(b, r, sizeof r);
}

int hbpl_append_page(hbpl_buf *out, const hbpl_page *page, const hbpl_buf *data)
{
    if (!out || !page || !data || (data->len && !data->data) || data->len > UINT32_MAX)
        return -1;
    if (page->paper_code < 0 || page->paper_code > 255)
        return -1;
    const bool custom = page->paper_code == 255;
    hbpl_buf *b = out;
    int e = 0;
    e |= buf_byte(b, 0x43);
    e |= attr_a1(b, 0x91, page->long_edge_feed ? 1 : 0);
    e |= attr_a1(b, 0x92, 1);
    e |= attr_a1(b, 0x93, 1);
    e |= attr_a1(b, 0x94, (uint8_t)page->paper_code);
    e |= attr_pair16(b, 0x95, 0xC2, custom ? page->custom_width : 0,
                     custom ? page->custom_height : 0);
    e |= attr_a1(b, 0x96, 3);
    e |= attr_pair16(b, 0x97, 0xC3, page->offset_x, page->offset_y);
    e |= attr_a1(b, 0x98, 0);
    e |= attr_a4(b, 0x99, page->page_number);
    e |= attr_c4(b, 0x9A, page->content_width, page->height);
    e |= attr_a1(b, 0x9B, page->blank ? 1 : 0);
    e |= attr_a1(b, 0x9C, 1);
    e |= attr_a1(b, 0x9D, page->color ? 0x8B : 0x09);
    e |= attr_a1(b, 0x9E, 2);
    e |= attr_a1(b, 0x9F, 5);
    e |= attr_a1(b, 0xA0, 8);
    e |= attr_a1(b, 0xA1, 0);
    e |= attr_c4(b, 0xA2, page->stride, page->height);
    e |= buf_byte(b, 0x51);   /* Q */

    uint8_t r[9] = { 0x52, 0xA3, 0xA1, 0x00, 0xA4, 0xB1, 0xA4 };
    uint8_t len[4];
    put_le32(len, (uint32_t)data->len);
    e |= hbpl_buf_append(b, r, 7);
    e |= hbpl_buf_append(b, len, 4);
    e |= hbpl_buf_append(b, data->data, data->len);
    e |= hbpl_buf_append(b, "SD", 2);
    return e ? -1 : 0;
}

int hbpl_append_job_trailer(hbpl_buf *out)
{
    if (!out)
        return -1;
    int e = buf_byte(out, 0x42);
    e |= buf_line(out, "\x1b%-12345X@PJL EOJ");
    return e ? -1 : 0;
}
