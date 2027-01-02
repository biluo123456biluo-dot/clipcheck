# clipcheck

[English](README.md)

**短视频发布前体检工具。** 上传抖音、小红书、B站、TikTok、YouTube Shorts
或 Instagram Reels 之前，先跑一条命令，看看平台会不会裁掉你的画布、
把音量压下去、让峰值削波，或者字幕快到根本看不完。

全部在本机用你自己的 ffmpeg 运行：不上传、不碰平台账号、零 Python 依赖。

```bash
clipcheck clip.mp4 --platform douyin
clipcheck clip.mp4 --platform xiaohongshu --subtitles subs.srt
clipcheck clip.mp4 --platform shorts --json --strict   # CI 用
clipcheck ./queue --recursive --platform douyin   # 批量体检一个文件夹
```

## 检查项

每项给出 `PASS` / `WARN` / `FAIL`（跑不了的检查报 `SKIP`，绝不冒充通过），
并附具体修复建议：

- **画布**：宽高比和分辨率是否符合平台预设（`douyin`、`douyin-lite`、
  `xiaohongshu`、`bilibili`、`tiktok`、`shorts`、`reels`，
  `clipcheck --list-platforms` 查看全部）。
- **编码**：帧率、视频编码（推荐 H.264）、像素格式（`yuv420p`）、
  时长和文件大小（对照近似的平台上限）。
- **Faststart**：解析 MP4 的 box 顺序，`moov` 在 `mdat` 之后就判 FAIL
  （播放器要下完整文件才能开始播）。
- **音频**：有没有音轨；用 ffmpeg `loudnorm` 实测综合响度和真峰值
  （目标 −14 LUFS，偏离超过 ±2 LU 警告，真峰值高于 −1 dBTP 判 FAIL）；
  长静音段（`silencedetect`）。
- **画面**：黑场段（`blackdetect`），比如导出带了黑头黑尾；2 秒以上冻结段（`freezedetect`），比如导出卡帧。
- **字幕**（可选，`.srt` / `.ass`）：单条时长、重叠、行长，以及
  **中文友好的阅读速度**检查：经验值是观众舒服的阅读速度约
  12 个中文字/秒或 20 个拉丁字符/秒，中文字逐个计数，中英混排合并计算。
  这是经验启发式，不是平台规则。

最后给出 100 分制总分（FAIL −15，WARN −5）和结论。真实示例输出见英文
README；`examples/make-demo.sh` 可以生成一条故意做坏的演示视频自己试。

## 安装

需要 Python 3.10+ 和 [ffmpeg](https://ffmpeg.org/download.html)
（`ffmpeg`、`ffprobe` 在 PATH 里）。

```bash
pip install clipcheck
clipcheck --help
```

退出码：`0` 通过，`1` 有 FAIL（`--strict` 时 WARN 也算），
`2` 用法错误 / 文件不存在 / 没装 ffmpeg。批量模式下单个文件读不了不会
中断整批：原地报错、其余照常检查，退出码为 `2`；`--subtitles` 只用于
单条视频。

`--json` 输出机器可读报告，结构见英文 README 的 JSON schema 一节；
也可以作为 GitHub Action 使用（见英文 README）。

## 说明

- 各平台时长/文件大小上限和安全区经常变、且因账号而异，这里的数字是
  近似护栏，见 [docs/platform-specs.md](docs/platform-specs.md)；
  画布尺寸是各平台普遍推荐的上传尺寸。
- clipcheck 只负责*检查*。要*修复*（竖屏画布、响度归一化、封面帧），
  看配套工具
  [shortvideo-pack](https://github.com/biluo123456biluo-dot/shortvideo-pack)：
  shortvideo-pack 打包，clipcheck 体检。
- 设计上不做登录、上传、代发自动化。你看报告，你自己发布。

## 许可

[MIT](LICENSE)
