# Omarchy sunset lake wallpaper

Source: Omarchy `themes/tokyo-night/backgrounds/4-sunset-lake.webp`.
Pinned upstream commit: `492b8837deea69663c7a5418871f07ed075a9686`.

https://github.com/omacom/omarchy/blob/492b8837deea69663c7a5418871f07ed075a9686/themes/tokyo-night/backgrounds/4-sunset-lake.webp

The original image includes the artist's signature, Louis Coyle. Credit remains with the original artist; cropping does not confer ownership or establish a separate artwork license. Consult upstream and the artist for redistribution rights.

- `sunset-lake-original.webp`: unchanged upstream image, 7680×3215.
- `sunset-lake-4k.webp`: centre-cropped 3840×2160 wallpaper.
- `sunset-lake-portrait.webp`: sunset-centred 1080×1920 crop (not a stretched landscape).

Derived with ImageMagick:

```bash
magick sunset-lake-original.webp -resize '3840x2160^' -gravity center -extent 3840x2160 -quality 92 sunset-lake-4k.webp
magick sunset-lake-original.webp -crop 1808x3215+3380+0 +repage -resize 1080x1920 -quality 92 sunset-lake-portrait.webp
```

## 轮换裁切(供 landscape/ 与 portrait/ 目录引用)

横版轮换图从原图等比放大到覆盖 3840×2160 的 5160×2160 图上，分别取西/中/东 3840×2160；竖版在 7680×3215 原图上取 1808×3215 竖条(x=0 / 3380 / 5872)，再缩到 1080×1920。中间横版与上文 `sunset-lake-4k.webp` 使用相同的居中裁切：

```bash
magick sunset-lake-original.webp -resize '3840x2160^' -gravity West   -extent 3840x2160 -quality 92 sunset-lake-west.webp
magick sunset-lake-original.webp -resize '3840x2160^' -gravity Center -extent 3840x2160 -quality 92 sunset-lake-4k.webp
magick sunset-lake-original.webp -resize '3840x2160^' -gravity East   -extent 3840x2160 -quality 92 sunset-lake-east.webp
magick sunset-lake-original.webp -crop 1808x3215+0+0    +repage -resize 1080x1920 -quality 92 sunset-lake-portrait-west.webp
magick sunset-lake-original.webp -crop 1808x3215+3380+0 +repage -resize 1080x1920 -quality 92 sunset-lake-portrait.webp
magick sunset-lake-original.webp -crop 1808x3215+5872+0 +repage -resize 1080x1920 -quality 92 sunset-lake-portrait-east.webp
```

当前工作树没有 `../landscape/`、`../portrait/` 的 chezmoi 符号链接源；本机已部署目录中可见相对链接指向 `omarchy/`。Noctalia 各输出轮换目录是否分别扫描，未在本仓库配置中验证。

Desktop configuration and first-apply instructions: `docs/niri-noctalia.md` in the dotfiles repository.
