/*
 * 在 PC 上验证 LittleFS 镜像能否被 MicroPython 自带的 lib/littlefs 挂载。
 *
 * 用法: lfs_mount_test <image> [block_size]
 * 这块代码只是在主机上模拟 Flash 的 read/prog/erase，然后调用和板子上
 * 完全相同的 lfs2 实现，能挂载基本就说明镜像格式（block_size / disk_version）
 * 与固件匹配。
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "lfs2.h"

static uint8_t *g_img = NULL;
static size_t g_size = 0;
static size_t g_block_size = 4096;
static long g_erases = 0;

static int bd_read(const struct lfs2_config *cfg, lfs2_block_t block,
                   lfs2_off_t off, void *buffer, lfs2_size_t size) {
    (void)cfg;
    memcpy(buffer, g_img + (size_t)block * g_block_size + off, size);
    return 0;
}

static int bd_prog(const struct lfs2_config *cfg, lfs2_block_t block,
                   lfs2_off_t off, const void *buffer, lfs2_size_t size) {
    (void)cfg;
    memcpy(g_img + (size_t)block * g_block_size + off, buffer, size);
    return 0;
}

static int bd_erase(const struct lfs2_config *cfg, lfs2_block_t block) {
    (void)cfg;
    memset(g_img + (size_t)block * g_block_size, 0xff, g_block_size);
    g_erases++;
    return 0;
}

static int bd_sync(const struct lfs2_config *cfg) {
    (void)cfg;
    return 0;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: %s <image> [block_size]\n", argv[0]);
        return 2;
    }
    if (argc > 2) {
        g_block_size = (size_t)strtoul(argv[2], NULL, 0);
    }

    FILE *f = fopen(argv[1], "rb");
    if (!f) {
        perror("open image");
        return 2;
    }
    fseek(f, 0, SEEK_END);
    g_size = (size_t)ftell(f);
    fseek(f, 0, SEEK_SET);
    g_img = malloc(g_size);
    if (!g_img || fread(g_img, 1, g_size, f) != g_size) {
        fprintf(stderr, "read image failed\n");
        return 2;
    }
    fclose(f);

    static lfs2_t lfs;
    struct lfs2_config cfg = {
        .context = NULL,
        .read = bd_read,
        .prog = bd_prog,
        .erase = bd_erase,
        .sync = bd_sync,
        .read_size = 32,
        .prog_size = 32,
        .block_size = (lfs2_size_t)g_block_size,
        .block_count = g_size / g_block_size,
        .cache_size = 512,
        .lookahead_size = 32,
        .block_cycles = 500,
    };

    printf("mounting %s: %zu bytes, %u blocks x %zu B ...\n",
           argv[1], g_size, (unsigned)cfg.block_count, g_block_size);

    int err = lfs2_mount(&lfs, &cfg);
    if (err) {
        fprintf(stderr, "FAIL: lfs2_mount -> %d\n", err);
        return 1;
    }

    struct lfs2_fsinfo fsinfo;
    if (lfs2_fs_stat(&lfs, &fsinfo) == 0) {
        printf("OK: mounted (lfs2 %d.%d, disk %d.%d, %u x %u B)\n",
               LFS2_VERSION_MAJOR, LFS2_VERSION_MINOR,
               fsinfo.disk_version >> 16, fsinfo.disk_version & 0xffff,
               (unsigned)fsinfo.block_count, (unsigned)fsinfo.block_size);
    }

    lfs2_dir_t dir;
    err = lfs2_dir_open(&lfs, &dir, "/");
    if (err) {
        fprintf(stderr, "FAIL: dir_open -> %d\n", err);
        return 1;
    }
    struct lfs2_info info;
    int nfiles = 0;
    while (lfs2_dir_read(&lfs, &dir, &info) > 0) {
        if (!info.name[0]) {
            continue;
        }
        printf("  %s  %s  %u bytes\n",
               (info.type == LFS2_TYPE_DIR) ? "d" : "-", info.name,
               (unsigned)info.size);
        nfiles++;
    }
    lfs2_dir_close(&lfs, &dir);

    /* 读一个文件，确认数据真的在 */
    lfs2_file_t file;
    if (lfs2_file_open(&lfs, &file, "/main.py", LFS2_O_RDONLY) == 0) {
        char buf[128];
        lfs2_ssize_t n = lfs2_file_read(&lfs, &file, buf, sizeof(buf) - 1);
        if (n > 0) {
            buf[n] = 0;
            printf("first line of /main.py: %s\n", strtok(buf, "\n"));
        }
        lfs2_file_close(&lfs, &file);
    }

    lfs2_unmount(&lfs);
    free(g_img);
    printf("PASS: image is valid littlefs2 (%d entries)\n", nfiles);
    return 0;
}
