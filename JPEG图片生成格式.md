# JPEG 动画 bin 格式规范（v1）

适用范围：BK7258 平台上，把一组已压缩好的 baseline JPEG 帧打包成单个 bin，
供固件上电读入 PSRAM 后循环播放。

- 格式版本：**v1（已冻结）**
- 字节序：**小端（little-endian）**
- 所有数值偏移：除特别说明外，均相对 **bin 文件起始**

---

## 1. 整体布局

```
偏移            内容
0x0000          header（32 B）
0x0020          帧表 frame_table[frame_count]（每项 8 B）
header_size     帧数据区（原始 JPEG 字节，逐帧 4 字节对齐）
total_size      bin 总长度
```

- 整个 bin **只有一份** header 和一张帧表，位于文件最前面。
- 帧数据区里是 N 段裸 JPEG，**没有**每帧独立的头。
- `header_size = 32 + frame_count * 8`（本身就是 4 的倍数）。

---

## 2. Header（32 字节）

| 偏移 | 类型 | 字段 | 固定值 / 规则 |
|---|---|---|---|
| 0x00 | u32 | `magic` | `0x4E49424A`（ASCII `'JBIN'`，字节序 `4A 42 49 4E`） |
| 0x04 | u16 | `version` | `1` |
| 0x06 | u16 | `header_size` | `32 + frame_count*8` |
| 0x08 | u16 | `width` | 图像宽，必须是 32 的倍数 |
| 0x0A | u16 | `height` | 图像高，必须是 32 的倍数 |
| 0x0C | u16 | `frame_count` | 帧数，1 ~ 255 |
| 0x0E | u16 | `fps` | 播放帧率，建议 25（与固件定时器一致） |
| 0x10 | u16 | `flags` | bit0=YUV422，bit1=baseline，其余位必须 0 |
| 0x12 | u16 | `reserved` | 必须 0 |
| 0x14 | u32 | `total_size` | 整个 bin 的字节数 |
| 0x18 | u32 | `crc32` | 数据区 CRC32；填 0 表示不校验 |
| 0x1C | u32 | `reserved2` | 必须 0 |

对应 C 结构体：

```c
#define ANIM_BIN_MAGIC    0x4E49424Au   /* 'JBIN' */
#define ANIM_BIN_VERSION  1u

typedef struct {
    uint32_t magic;          /* 'JBIN' */
    uint16_t version;        /* 1 */
    uint16_t header_size;    /* 32 + frame_count*8 */
    uint16_t width;
    uint16_t height;
    uint16_t frame_count;
    uint16_t fps;
    uint16_t flags;          /* bit0=YUV422, bit1=baseline */
    uint16_t reserved;       /* 0 */
    uint32_t total_size;
    uint32_t crc32;          /* 0 = 不校验 */
    uint32_t reserved2;      /* 0 */
} anim_bin_hdr_t;            /* 32 B */
```

Header 的 32 字节排列（以小端写出）：

```
[0x00] 4A 42 49 4E   magic 'JBIN'
[0x04] 01 00         version = 1
[0x06] xx xx         header_size
[0x08] xx xx         width
[0x0A] xx xx         height
[0x0C] xx xx         frame_count
[0x0E] xx xx         fps
[0x10] 03 00         flags
[0x12] 00 00         reserved
[0x14] xx xx xx xx   total_size
[0x18] xx xx xx xx   crc32
[0x1C] 00 00 00 00   reserved2
```

---

## 3. 帧表

紧跟 header，共 `frame_count` 项，每项 8 字节：

```c
typedef struct {
    uint32_t offset;   /* 从 bin 文件开头算的绝对偏移 */
    uint32_t size;     /* 该帧 JPEG 字节数 */
} anim_bin_frame_t;    /* 8 B */
```

约束：

- `frame_table[0].offset == header_size`
- 每项 `offset` 4 字节对齐
- 每项 `offset + size <= total_size`
- 帧之间按顺序、不重叠
- 允许帧与帧之间有 1~3 字节补零（对齐用）

---

## 4. 帧数据区

- 内容是**原始 JPEG 字节**，不重编码、不加任何头。
- 每帧起始地址 4 字节对齐，不足补 `0x00`。
- 最后一帧结束后也补齐到 4 字节，`total_size` 就是补齐后的文件长度。

---

## 5. CRC32

- 覆盖区间：`[header_size, total_size)`，即帧表之后到文件末尾的全部字节（含补零）。
- 算法：标准 CRC32（多项式 `0xEDB88320`，初值 `0xFFFFFFFF`，结果取反），等价于
  Python `zlib.crc32(data)`、zlib 默认 crc32。
- `crc32 = 0` 表示不做校验；非 0 时固件必须校验，失败则拒绝播放。

---

## 6. 工具生成规则

1. 按文件名中的数字升序排序（不要求连续，例如缺 2 号也可以）。
2. 逐帧读取原始 JPEG 字节，**不做任何转码**。
3. 计算：
   - `header_size = 32 + N * 8`
   - 逐帧写帧表，每帧 4 字节对齐，记录 `offset/size`
   - `total_size` = 全部补齐后的长度
   - `crc32` = 数据区 CRC32
4. 写出 header + 帧表 + 数据区。

### 生成前必须校验（任一不通过则报错，不出 bin）

| 检查项 | 要求 |
|---|---|
| SOF 标记 | 只允许 `SOF0`（baseline）；拒绝 `SOF1/SOF2`（渐进）等 |
| 采样因子 | Y = 2×1，Cb/Cr = 1×1（即 4:2:2） |
| 分量数 | 3（YCbCr）；拒绝灰度、CMYK |
| 宽 / 高 | 均为 32 的倍数，且所有帧一致 |
| Huffman 表 | 标准表；SOS 中每个分量的 DC/AC 表号一致，取值 `0x00` 或 `0x11` |
| restart interval | 可有可无（本平台支持 DRI），但建议不加 |
| 单帧大小 | ≤ 96 KB（固件 `ANIM_MAX_JPG`） |
| 帧表自检 | `offset >= header_size`、`offset + size <= total_size`、首项 = `header_size` |

---

## 7. 固件解析规则

1. 读 32 字节 header，校验：
   - `magic == 0x4E49424A`
   - `version == 1`
   - `header_size == 32 + frame_count*8`
   - `total_size` 与实际读取长度一致
   - `frame_count` 在 1~255
   - `width/height` 为 32 的倍数
2. 读帧表，逐项校验边界与 `size <= ANIM_MAX_JPG`。
3. `crc32 != 0` 时校验数据区；失败则回退。
4. 任何校验失败：**回退到内嵌数据或黑屏**，不得带着可疑数据启动硬解。
5. 宽高以 header 为准（固件据此设置帧缓冲、行分块、LVGL 图片描述符）。

---

## 8. 完整示例

素材：60 帧、256×256、25 fps。

| 字段 | 值 |
|---|---|
| magic | `0x4E49424A` ('JBIN') |
| version | 1 |
| header_size | 512 (0x200) |
| width × height | 256 × 256 |
| frame_count | 60 |
| fps | 25 |
| flags | 0x0003 |
| total_size | 194120 (0x2F648) |
| crc32 | 0x8A263997 |

Header 32 字节：

```
4A 42 49 4E 01 00 00 02 00 01 00 01 3C 00 19 00
03 00 00 00 48 F6 02 00 97 39 26 8A 00 00 00 00
```

帧表（节选）：

```
frame_table[ 0] = { offset=0x00000200 (512),    size=3161 }
frame_table[ 1] = { offset=0x00000E5C (3676),   size=3219 }   /* 512+3161=3673，补 3 字节 */
frame_table[59] = { offset=0x0002E9A0 (190944), size=3175 }   /* 末尾补 1 字节到 194120 */
```

---

## 9. 版本记录

| 版本 | 说明 |
|---|---|
| v1 | 首个固定版本：header 32 B + 帧表 8 B/项 + 4 字节对齐，magic `'JBIN'` |

约定：

- 字段含义不变、只是数值不同 → 仍为 v1，不改版本号。
- 结构布局变化（增删字段、改字段宽度/顺序）→ 版本号 +1，且固件需同步升级。
- `reserved` / `reserved2` 预留给后续扩展，必须填 0；解析方忽略未知字段。

---

## 10. 常见坑

1. **渐进式 JPEG**：`SOF2` 硬解不支持，必须在工具里拒绝。
2. **4:2:0 / 4:4:4**：硬解只接受 4:2:2（Y=2×1，Cb/Cr=1×1）。
3. **宽高不是 32 的倍数**：硬解按 32 像素对齐出数，会花屏或越界。
4. **optimized Huffman**：部分编码器的 DC/AC 表号组合不是 `0x00/0x11`，会被驱动拒绝，请使用标准表。
5. **帧不对齐**：帧数据必须 4 字节对齐；固件虽然会拷到对齐缓冲再解码，但格式仍按对齐生成，便于将来零拷贝。
6. **尺寸与固件不一致**：固件若把宽高写死，换素材必须同步改，或改为从 header 读取。
7. **magic 写错/漏写**：会直接判定为非法 bin，固件回退。
