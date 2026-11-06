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

---

## v2 — הדרקון בעולם · IMG_4577 (הבימוי של נועה, 06.11.2026)

הדרקון יושב בעולם של הצילום: כשהאייפון זז הוא נשאר במקום ביחס לרחוב, וגדל או קטן לפי המרחק מהמצלמה. אין הסתרה ואין צל.

### מה יש בתיקייה

| קובץ | מה זה |
|---|---|
| `director/directions/IMG_4577_25p_world.json` | **הבימוי.** המקור של כל השאר. |
| `solve/IMG_4577_25p_world.json` | המצלמה של האייפון בכל פריים (שחזור). |
| `solve/IMG_4577_25p_tracks.json` | נקודות המעקב שהשחזור חושב מהן. |
| `tracking/IMG_4577_25p.json` | זיהוי הפנים שלה בכל פריים (לכיוון האוטומטי). |
| `blender/IMG_4577_25p_world.blend` | הסצנה שנבנתה מהבימוי. |
| `renders/IMG_4577_25p_world_dragon.mov` | **השכבה:** ProRes 4444 עם alpha, 25fps, 610 פריימים, 1080×1920. מעל `plates/IMG_4577_25p.mov` מפריים 0. |
| `renders/IMG_4577_25p_world_preview.mp4` | תצוגה מקדימה: השכבה מעל הצילום. |
| `tools/`, `director/world.html` | הקוד בדיוק כמו שהיה כשזה נוצר. |

ה-plate עצמו (394MB) לא שוכפל. הוא נוצר מחדש מהמקור עם `tools/make_plate.py`, ראו למטה.

### פורמט הבימוי (JSON)

כל המספרים הם בפיקסלים של ה-plate (1080×1920, ‏(0,0) = שמאל-למעלה) ובפריימים של ה-plate (25fps, מ-0).

```json
{
  "version": 1, "space": "world", "plate": "IMG_4577_25p",
  "fps": 25, "frames": 610, "width": 1080, "height": 1920,
  "settings": { "dragonMeters": 1, "dragonSize": 0.6, "...": "סליידרי הטיוטה" },
  "waitSpot": { "f": 0, "x": 324, "y": 806, "size": 648 },
  "dragon": [ { "f": 150, "x": 1524, "y": 784, "size": 479, "face": -1 } ],
  "fires":  [ { "f": 128, "aim": { "x": 746, "y": 785 }, "aimDepth": 8.2 } ],
  "face":   [ { "f": 0, "x": 0, "y": 0 } ]
}
```

- **`dragon`** — המפתחות של הדרקון.
  - `x`, `y`: איפה מרכז הדרקון על המסך בפריים `f`. מותר גם מחוץ לפריים.
  - `size`: כמה פיקסלים רוחב הוא נראה שם.
  - מ-`size` ומ-`dragonMeters` (הרוחב האמיתי שלו במטרים) יוצא המרחק מהמצלמה: `מרחק = focal × dragonMeters / size`.
  - מהמיקום והמרחק, דרך המצלמה של אותו פריים, יוצאת נקודה בעולם. בין המפתחות הדרקון נע בקו מעוגל (Catmull-Rom) בעולם.
  - `face`, לא חובה: `-1` = פונה שמאלה, `1` = ימינה, `"auto"` = חזרה לכיוון האוטומטי. חל מהמפתח הזה והלאה.
- **`fires`** — נשיפות.
  - `f`: הפריים שבו ה-FireBreath מתחיל. כל נשיפה היא 100 פריימים, והאש עצמה בפריימים 25–75 שלה.
  - `aim`: לאן היא מכוונת, על המסך בפריים `f`, במרחק של הדרקון (או `aimDepth` מטרים, אם קיים).
- **`face`** — תיקוני פנים ידניים, אם הזיהוי פספס.
- **`waitSpot`, `settings`** — בשביל "צור טיוטה". הם לא משפיעים על הרינדור, חוץ מ-`dragonMeters`.

**מצלמה (`solve/…_world.json`):**
- `focal_px` = 1600, ונקודת המרכז ב-`principal_px`.
- `cams[f]`: `C` = מיקום במטרים, ו-`R` = מטריצה 3×3 שהעמודות שלה הן ימין / למעלה / אחורה של המצלמה בעולם. המצלמה מסתכלת אל ‎`-R[:,2]`.
- `quality`: `solved` = מדויק (~1px), `chained` = בקירוב, נמשך פריים-לפריים בפאנים מהירים.
- העולם: מטרים, Z למעלה, הרצפה משוערת ב-1.35 מ' מתחת לטלפון.

### לשחזר (מתוך `Post Production Route/`)

אם רק הבימוי השתנה, מספיקים שלבים 5–7. שלבים 1–4 צריך רק אם מתחילים מאפס.

1. **Plate מהמקור** (המקור רק נקרא):
   ```
   python tools/make_plate.py "iPhoneShots/טסט מצולם מיראז׳/IMG_4577.MOV" IMG_4577_25p --hdr
   ```
   המקור: אייפון 17 Pro, 4K HDR (HLG), ‏24fps. התוצאה: 1080×1920, ‏25fps (כל פריים נשמר), SDR.
2. **זיהוי פנים + פריימי proxy לכלי:**
   ```
   C:/Users/noaba/.venvs/dragon-post/Scripts/python.exe tools/track_person.py IMG_4577_25p
   ```
3. **מעקב נקודות.** נפתח חלון בלנדר, והוא נסגר לבד:
   ```
   blender.exe --factory-startup --python tools/track_plate.py -- IMG_4577_25p
   ```
4. **שחזור המצלמה:**
   ```
   C:/Users/noaba/.venvs/dragon-post/Scripts/python.exe tools/solve_rotation.py IMG_4577_25p
   ```
5. **הבימוי:** מעתיקים את `director/directions/IMG_4577_25p_world.json` מהתיקייה הזו אל `director/directions/`.
   - אפשר לערוך אותו בכלי: http://localhost:5181/director/world.html?plate=IMG_4577_25p
   - את השרת מפעילים עם `tools/director_server.py`.
6. **בלנדר:**
   ```
   blender.exe -b --factory-startup --python tools/build_world_scene.py -- IMG_4577_25p
   blender.exe -b blender/IMG_4577_25p_world.blend -a
   ```
7. **השכבה:**
   ```
   python tools/make_layer.py IMG_4577_25p_world
   ```

`blender.exe` = `C:/Program Files/Blender Foundation/Blender 5.0/blender.exe` (5.0.1).

---

## v3 — michal · IMG_4577 (הבימוי של נועה, נשמר 06.11.2026 17:32)

אותו מסלול "עולם" כמו `v2 - world IMG_4577`, עם הבימוי המעודכן:

- 18 מפתחות דרקון.
- נשיפות בפריימים 104, 354 ו-491.
- שינויי כיוון בפריימים 262, 278, 449, 492, 497 ו-540.

**עוד לא רונדר.** כשירונדר, השכבה והתצוגה המקדימה ייכנסו ל-`renders/` כאן, וקובץ הבלנדר ל-`blender/`.

### מה יש בתיקייה

- `director/directions/IMG_4577_25p_world.json` — **הבימוי**.
- `solve/` — שחזור המצלמה (זהה ל-v2).
- `tracking/` — זיהוי הפנים (זהה ל-v2).
- `tools/` + `director/world.html` — הקוד ברגע השמירה. הכלי כבר כולל בחירה מרובה והעתקה/הדבקה.

הפורמט ושלבי השחזור מתוארים ב-`../v2 - world IMG_4577/README.md`. כדי לחזור לבימוי הזה, מעתיקים את קובץ הבימוי מכאן אל `director/directions/` (שלב 5 שם).

---

## v3.1 — michal fire · IMG_4577 (06.11.2026)

הבימוי של michal, עם האש החדשה שנועה אישרה בכלי הבימוי.

### מה השתנה מ-v3 - michal

- **הבימוי:** היעד של הנשיפה ב-354 זז שמאלה, ל-(−14, 1005), ו-`fireInherit` עלה ל-1. נוסף `fireAim` = 1.
- **האש יוצאת מהפה:** כל כדור יוצא מהפה בכיוון שהראש פונה אליו באותו רגע. כשהדרקון זז באמצע נשיפה, האש זזה איתו.
- **הראש מכוון אל המטרה:** בזמן הנשיפה הגוף מסתובב כך שהראש מכוון אל היעד.
  - הסיבוב חלק, עד ±50° לצדדים ו-±40° למעלה או למטה מהצד שהדרקון פונה אליו.
  - הראש לא מסתכל לאחור. כשהיעד מאחוריו, האש יוצאת קדימה.
  - `fireAim`: 0 = לאן שהגוף פונה, 1 = תמיד אל המטרה.
- **סחיפה:** כל כדור יורש חלק ממהירות הפה, לפי `fireInherit` (1 = כל המהירות).
- **תיקון באג בכיוון הראש:** החישוב לקח את הסיבוב של הראש בקואורדינטות הלא נכונות. פרטים ב-`AGENTS.md`.

### הקבצים

- `renders/IMG_4577_25p_world_dragon.mov` — השכבה: ProRes 4444 עם alpha, 25fps, 610 פריימים, מעל `plates/IMG_4577_25p.mov` מפריים 0.
- `renders/IMG_4577_25p_world_preview.mp4` — תצוגה מקדימה.
- `director/directions/IMG_4577_25p_world.json` — הבימוי.
- `blender/` — הסצנה.
- `solve/`, `tracking/` — שחזור המצלמה וזיהוי הפנים.
- `tools/`, `director/world.html` — הקוד ברגע הרינדור.

הפורמט ושלבי השחזור מתוארים ב-`../v2 - world IMG_4577/README.md`.

---

## v4 — טסט החלפת מסך · A001_10251952_C581 (06.11.2026)

הפריוויו של `v3.1 - michal fire` (הצילום + הדרקון) על המסך של הטלפון ביד, בשוט מהסט.

- **הקובץ:** `renders/A001_C581_screen_test.mp4` — 1080×1920, ‏25fps, 852 פריימים.
- **התזמון:** הפריוויו מתחיל יחד עם השוט, ונעצר על הפריים האחרון שלו (610) עד הסוף.
- **ממשק אפליקציית המצלמה** נשאר מעל, חי מהמקור: הטיימר ממשיך לרוץ.
- **האגודל** נשאר לפני המסך.

### אפטר אפקטס

`screen/A001_C581_25p_cornerpin_*.txt` — נתוני Corner Pin (ארבע הפינות של אזור התמונה באפליקציה, לכל פריים):

- `_1080` לקומפוזיציה ב-1080×1920.
- `_2160` לקומפוזיציה ב-4K של המקור (2160×3840).
- **שימוש:** שמים את השכבה החדשה מעל השוט, מוסיפים לה Effect → Distort → Corner Pin, מסמנים את ה-Corner Pin בטיימליין ומדביקים (Ctrl+V).

### איך זה נבנה (מתוך `Post Production Route/`)

1. **Plate מהמקור** (המקור רק נקרא):
   ```
   python tools/make_plate.py "iPhoneShots/טסט מצולם מיראז׳/A001_10251952_C581.mov" A001_C581_25p
   ```
2. **מעקב לפי קצוות המסך:**
   ```
   tools/screen_track.py A001_C581_25p 505,375 805,380 795,920 495,920
   ```
   - עם מפתחות פינות ידניים במקומות הקשים: `screen/A001_C581_25p_keys.json`.
3. **נעילה על הכפתורים האדומים של האפליקציה:**
   ```
   tools/screen_track_ui.py A001_C581_25p
   ```
   - 816 פריימים מהכפתורים, 23 מהקצוות, ו-13 בהשלמה (בתוך ה-whip pan).
   - קובץ הבדיקה: `screen/…_track.mp4`. ירוק = מהכפתורים, צהוב = מהקצוות, אדום = השלמה.
4. **ההרכבה:**
   ```
   tools/screen_replace.py A001_C581_25p "<הפריוויו>" A001_C581_screen_test
   ```
   - **הממשק:** מה שלא זז על המסך הישר לאורך השוט.
   - **האגודל:** "קפסולה" סביב נקודות האגודל של MediaPipe Hands, חתוכה לפי צבע עור.

### מגבלות ידועות

- **שיער:** במקומות שבהם שיער עובר מעל המסך (בערך 300–330 ו-420–490), התמונה החדשה נצבעת מעליו.
- **ה-whip pan (287–300):** המסך מושלם בהערכה, והתמונה שם מטושטשת ממילא.
- **מראה המסך:** אין החזר אור ואין התאמת בהירות למסך. יש רק טשטוש קל כמו הפוקוס של הטלפון.

---

## v5 — noa · IMG_4577 + החלפת מסך (06.11.2026)

הבימוי של נועה אחרי michal:

- 24 מפתחות דרקון ו-3 נשיפות (158, 403, 512).
- הגודל האמיתי 1.8 מ', `fireAim` 1, `fireInherit` 1.
- **עדיין בלי התגברות אש בנשיפה האחרונה.** ההתגברות נוספה לכלי ולבלנדר אחרי הרינדור הזה.

### הקבצים

- `renders/IMG_4577_25p_world_dragon.mov` — שכבת הדרקון: ProRes 4444 עם alpha, 610 פריימים, מעל `plates/IMG_4577_25p.mov`.
- `renders/IMG_4577_25p_world_preview.mp4` — הדרקון מעל הצילום.
- `renders/A001_C581_screen_noa.mp4` — אותו פריוויו על מסך הטלפון בשוט A001_C581 (852 פריימים). המעקב זהה ל-`v4 - screen test A001`.
- `screen/…_cornerpin_*.txt` — נתוני Corner Pin לאפטר.
- `director/`, `solve/`, `tracking/`, `blender/`, `tools/` — הבימוי, השחזור והקוד ברגע הרינדור.

איך משחזרים: `../v2 - world IMG_4577/README.md` (לשכבה), ו-`../v4 - screen test A001/README.md` (לטלפון).

---

## v5.2 — noa + michalFixes · IMG_4577 + החלפת מסך (06.11.2026)

הבימוי של נועה אחרי התיקונים של מיכל:

- **נשיפות:** 158, 403 ו-503.
- **התגברות אש** בנשיפה האחרונה, מפריים 542, ×2.5, ממשיכה עד סוף הקליפ.
- **מפתחות** 362–431 הוזזו.
- **הגדרות:** הגודל האמיתי 1.8 מ', `fireAim` 1, `fireInherit` 1.

### הקבצים

- `renders/IMG_4577_25p_world_dragon.mov` — שכבת הדרקון: ProRes 4444 עם alpha, 610 פריימים, מעל `plates/IMG_4577_25p.mov`.
- `renders/IMG_4577_25p_world_preview.mp4` — הסרטון הפנימי: הדמות והדרקון.
- `renders/A001_C581_screen_noa_michalFixes.mp4` — הסרטון הפנימי על מסך הטלפון בשוט A001_C581.
  - feather של פיקסל אחד על קצה המסך (`--feather 1`).
- `screen/…_cornerpin_*.txt` — נתוני Corner Pin לאפטר.
- `director/`, `solve/`, `tracking/`, `blender/`, `tools/` — הבימוי, השחזור והקוד ברגע הרינדור.

### שינויים בקוד בגרסה הזו

- **ההתגברות** (`surge` על נשיפה): בכלי ובבלנדר. מתוארת ב-`tools/build_world_scene.py` (`surge_at`) וב-`director/world.html`.
- **נשיפות שנוגעות זו בזו** (403 נגמרת ב-503, בדיוק כשהבאה מתחילה) עוברות לטרק FireBreath נוסף ב-NLA. בלי זה הבנייה נכשלה.
- **feather של המסך:** הוגדר כפרמטר ב-`tools/screen_replace.py`.

איך משחזרים: `../v2 - world IMG_4577/README.md` (לשכבה), ו-`../v4 - screen test A001/README.md` (לטלפון).
