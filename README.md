# 七姐妹白崖 / The Chalk Coast

[在作品官网观看静帧、短片与 360° 全景 · View the gallery](https://w1379.com/works/seven-sisters/)

从英国东萨塞克斯的 Cuckmere 河口望向东岸，第一座白崖 Haven Brow 挡住大半视野。更远的几道崖面逐层变窄，最后在 Belle Tout 的塔影下没入海平线。这个 Blender 工程以英国环境署的激光雷达高程重建海岸，在同一片地形上拍摄崖顶、花丛、木丁坝和日落。

[观看 24 秒定稿 · Birling Sunset Cut](https://github.com/w1379/Seven-Sisters-Cliffs/releases/download/v1.0.0/The-Chalk-Coast-Birling-Sunset-Cut.mp4) · [下载四幅 2K 原图](https://github.com/w1379/Seven-Sisters-Cliffs/releases/download/v1.0.0/DLSS5-stills-2K.zip)

![01 · Haven Brow。近处白崖的侵蚀沟向砾滩延伸，后方几座海岬沿海岸递次展开](docs/gallery/01.webp)

*01 · Haven Brow。崖脚的一线黑色砾滩，把白垩和海水分开。*

| 10 · 海风里的野花 | 14 · 河口的旧木丁坝 |
| :---: | :---: |
| ![四朵紫红色矢车菊属野花伸出草丛，远处的白崖落在焦外](docs/gallery/10.webp) | ![木丁坝从砾滩伸入海中，阴云下的白崖仍被一道天光照亮](docs/gallery/14.webp) |

![12 · 从 Birling Gap 回望海岸。夕阳掠过草坡，背光的崖面一直延伸到远方](docs/gallery/12.webp)

*12 · Birling Gap。站在海岸的另一端向西看，最后一束光从草坡落到海面。*

四幅展示图来自双遍 DLSS 5 摄影定稿。仓库从空场景重建可编辑的 Blender 工程，公开渲染使用原生 Cycles。**短片定稿保留 09 号高位航拍片头，以修订草坡后的 12 号夕照收尾。** 上面的 01 号照片是独立静帧。

## 从源码拍出第一张图

需要 Blender 5.2 LTS 和 Python 3.12。以下命令从仓库根目录运行。Windows 上会自动查找 Blender 5.2 的标准安装路径，其他位置可用环境变量 `BLENDER` 指向可执行文件。

```sh
git clone https://github.com/w1379/Seven-Sisters-Cliffs.git
cd Seven-Sisters-Cliffs
python tools/inputs.py
python tools/project.py build
python tools/project.py preview 01
```

第一条 Python 命令下载约 144 MiB 的地形、材质、天空及音轨，并按 SHA-256 校验。构建会写出 `Seven Sisters.blend` 和 `film/The Chalk Coast - Extended.blend`。前者可自由观察地形并切换天气与摄影机，后者打开后是可编辑的六镜头剪辑和两条声音分轨。预览位于 `outputs/preview/01 - Haven Brow.png`。

## 静帧和影片

```sh
python tools/project.py stills 01 10 14 12
python tools/project.py frames
python -m pip install -r requirements-film.txt
python tools/finish.py
```

静帧保存为 `renders/` 中的长边 3840 像素、16 位 PNG。影片输出为 `outputs/Birling-Cycles.mp4`，1920 × 816、24 fps、24 秒，带立体声。编码需要支持 libx264 和 zscale 的 FFmpeg。可先用 `python tools/project.py frames --shot 12 --frame 1` 单独渲染收尾第一帧。

| 影片时间 | 摄影机 |
| --- | --- |
| 0–5 秒 | 09 · 航拍掠过 Haven Brow |
| 5–8.5 秒 | 11 · 降到碎浪的高度 |
| 8.5–12.5 秒 | 10 · 风中的野花 |
| 12.5–16.5 秒 | 14 · 木丁坝上的浪和回流 |
| 16.5–20.5 秒 | 06 · 阵雨下的守望员小屋 |
| 20.5–24 秒 | 12 · Birling Gap 的最后一束光 |

**For English-speaking builders.** Install Blender 5.2 LTS and Python 3.12, fetch the pinned inputs, then run the build and preview commands above. The builder produces a packed landscape and a six-shot edit with separate music and surf tracks. `SS_DEVICE=CPU` selects CPU rendering. The release includes the finished film and four full-resolution exhibition stills.

[源码导读与复现说明](docs/reproduction.md) · [素材、音乐及地图署名](THIRD_PARTY.md) · [原创代码 MIT 许可](LICENSE)
