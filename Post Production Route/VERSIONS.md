# VERSIONS

Notes for each approved version of the post-production pipeline, oldest first. Each version is a tagged commit (`post-v1` … `post-v5.2`). The renders and `.blend` files mentioned below are not in git: they are in the local folder `Post Production Route/versions/<version>/`.

---

## v1 — שכבת מסך ("פילטר מעל התמונה")

הדרקון מבוים בפיקסלים של המסך. הוא לא קשור לעולם: כשהאייפון זז, הדרקון נשאר במקום על המסך.

- **הבימוי:** `director/directions/IMG_6732_25p.json`, כמו שנשמר ב-25.10.2026.
- **השכבה:** `renders/IMG_6732_25p_dragon.mov`, ProRes 4444 עם alpha, 25fps, 808 פריימים.
  - יושבת על `plates/IMG_6732_25p.mov` מפריים 0.
- **תצוגה מקדימה:** `renders/IMG_6732_25p_preview.mp4`.
- **הסצנה:** `blender/IMG_6732_25p_dragon.blend`.
- **הקוד שייצר אותה:** `tools/`, `director/index.html`.

### לשחזור

מריצים מתוך `Post Production Route/` עם הקבצים של התיקייה הזו:

```
blender.exe -b --factory-startup --python tools/build_blender_scene.py -- IMG_6732_25p
blender.exe -b blender/IMG_6732_25p_dragon.blend -a
python tools/make_layer.py IMG_6732_25p
```
