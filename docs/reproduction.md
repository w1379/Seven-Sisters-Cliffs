# 重建《白垩海岸》

场景坐标单位为米。X 轴沿海岸向东，Y 轴向陆地，Z=0 是场景潮面。网格原点取英国国家格网 E552120、N97600，核心崖段约 3.7 公里。地貌主体来自测量。崖脚的侵蚀洞、崩落石块、浪沫、建筑细部和野花则在这个尺度上制作。

## 到哪里编辑

| 要改的内容 | 源码 |
| --- | --- |
| 白崖、砾滩和谷地 | [terrain.py](../terrain.py) 从激光雷达断面建立崖顶、崖壁、滩和岩台网格，叠加燧石层和风化起伏。 |
| 山坡上的草色与灌丛 | [pasture_surface.py](../pasture_surface.py)、[scrub.py](../scrub.py) 和 [Birling 的局部修订](../work/pasture-finish/) 处理植被分布、冠层及夕照下容易显出重复的草坡。 |
| 海面与近岸碎浪 | [coast.py](../coast.py)、[surf_detail.py](../surf_detail.py) 与 [木坝镜头](../work/extended/insert_breakers.py) 分别控制海面、崖脚碎浪和定点破碎的波组。 |
| 花草与风 | [details.py](../details.py) 生成植株，[insert_botany.py](../work/extended/insert_botany.py) 为同一组花头、花茎和草叶增加根部固定的风摆。 |
| 光照与构图 | [studio.py](../studio.py)、[rainlight.py](../rainlight.py)、[pasture_light.py](../pasture_light.py) 组织晴空、过境阵雨和傍晚；静帧 01 和影片 09 使用不同的摄影机。 |
| 六镜头剪辑与声音 | [build_project.py](../work/extended/build_project.py) 构建摄影机场景条带和分轨；[make_mix.py](../work/extended/audio/make_mix.py) 保留原混音的节选、渐变、频响和增益。 |

## 输入、设备和输出

- `python tools/inputs.py` 下载固定的发行附件，先核对整个 ZIP，再按文件核对 SHA-256。离线可用 `python tools/inputs.py --archive /path/to/coast-inputs-v1.zip`。单独检查现有素材用 `python tools/inputs.py --check`。[输入清单](../tools/inputs.json)
- 普通 Python 调度 Blender。网格和节点运行在 Blender 自带的 Python 中，不需要在系统 Python 安装 `bpy`。Cycles 自动选择受支持的设备。以 PowerShell 指定 CPU 可用 `$env:SS_DEVICE = 'CPU'`。
- `python tools/project.py build` 从空场景开始，完整植被会参与建模。只改影片剪辑时，可用 `python tools/project.py edit` 从已有主场景重建剪辑。两个可编辑项目合计约 0.97 GB。
- `preview` 默认渲染 01 号机位，长边 640 像素、6 样本。完整静帧用 108 样本上限和自适应采样。花朵保留 4:3，木丁坝保留其独立画幅。
- `frames` 输出每镜独立的 16 位 sRGB PNG。花镜按 2560 × 1088 渲染，编码前在线性光中缩到全片的 1920 × 816。其余镜头直接按影片尺寸渲染。六镜采样上限依次为 30、32、84、40、36、30。
- `tools/finish.py` 逐帧检查尺寸，把显示空间转换到 Rec.709，按原始剪点编码 H.264，并将两条 48 kHz 立体声分轨相加。完整底片与编码中间文件建议预留 15 GB。
- 若要从原录音重新混音，分别将[海浪录音](https://cdn.freesound.org/previews/368/368389_1167439-hq.mp3)与[配乐录音](https://audio.chriszabriskie.com/cylinders/cylinders-06.m4a)存为 `work/extended/audio/sources/brighton.mp3` 和 `cylinders-06.m4a`（同一目录），安装 SciPy、NumPy 和带 libsoxr 的 FFmpeg，再运行 `python work/extended/audio/make_mix.py`。常规构建直接使用输入包内已校验的分轨。[音乐与数据署名](../THIRD_PARTY.md)

## 核验版本

在 Blender 5.2.5 LTS 和 Python 3.12 下从源码生成了主场景与六镜头工程，并实渲 README 四个机位的原生预览。剪辑检查会重新读取工程，核对 576 帧的剪点、原版 42 mm 航拍机位、片尾草坡修订、内嵌图像和双轨音频。可以在仓库根目录运行：

```sh
blender -b "film/The Chalk Coast - Extended.blend" --python-exit-code 1 -P tools/check_edit.py
```

发行影片是定稿母版。原生 Cycles 重建保留其取景、场景、六处镜头内容和声音。采样、降噪、显卡驱动及发行母版使用的后期都会影响逐像素结果。四张展览原图的尺寸与 SHA-256 见[摄影清单](gallery/originals.json)。
