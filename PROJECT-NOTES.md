# 🐉 Dragon AR — project notes (Hebrew)

פרופ לסרט של מיכל. סצנה שבה ילד פותח "פילטרים" בסנאפצ׳ט — הפילטר הוא דרקון שחג סביב הבחורה שבפריים ויורק עליה אש.

**סטטוס: v3.** מודל דרקון מרוגג-אוטומטית (UniRig) עם 2 אנימציות אמיתיות — `Fly` ו-`FireBreath` (ראו [DragoNoa/DragoNoa/HANDOVER.md](DragoNoa/DragoNoa/HANDOVER.md)). **רישיון המודל הבסיסי עדיין לא אומת** — לא לשימוש בסרט לפני בדיקה. כלי כיוונון מלא (Debug mode) — ראו [DEBUG.md](DEBUG.md) (טכני) ו-[FLOW.md](FLOW.md) (מדריך לבמאית: מה כל סליידר עושה).

התנועה של v3 תוכננה ונבדקה קודם בסימולציה דו-ממדית — **Dragon Flight Sandbox** (הקישור ב-`AGENTS-local.md`). שמות הסליידרים זהים בשניהם, אז ערכים עוברים ישירות.

---

## הרעיון בקצרה

- בטעינה בוחרים מצלמה: **אחורית** (לצלם מישהו אחר) או **קדמית** (סלפי, מוצגת הפוכה כמו מראה)
- MediaPipe מזהה את הגוף של הדמות (BlazePose): ראש + כל נקודות הגוף הנראות
- הדרקון **בגודל קבוע** (`DRAGON_SIZE`) וחג סביב הדמות ב"שטח הריק" שסביבה: בוחר נקודה פנויה, עף אליה במסלול מעוגל, מרחף, ממשיך הלאה
- כל כמה עצירות הוא נכנס קרוב לפנים, קופא, מסתובב לפרופיל עם האף על הפנים, יורק אש וממשיך לעוף
- אף פעם לא יוצא מהמסך יותר ממה שמותר (`EDGE_OVERHANG`); אף פעם לא חונה על הדמות, אבל מותר לו לחצות מעליה (מהר, בגב למצלמה)
- בלי פנים בפריים — חג באמצע המסך ולא תוקף
- הכל נצלם על המסך עצמו — ה-live feed נכנס לחומר הגלם של הסרט

---

## סטאק

| שכבה | טכנולוגיה | למה |
|---|---|---|
| גוף | **MediaPipe Pose (BlazePose)** | 33 נקודות גוף בזמן אמת, רץ בדפדפן |
| AR רינדור | **Three.js** (OrthographicCamera) | overlay שקוף על וידאו, pseudo-AR ב-screen space |
| מודל | **GLTF/GLB** + AnimationMixer | `3DAssets/dragon_animated` — 55 עצמות (כולל `jaw`), 2 clips: `Fly` (32f) ו-`FireBreath` (96f), שניהם 24fps |
| פריסה | **Netlify drop** (תיקייה) | HTTPS נדרש ל-getUserMedia על iOS Safari |

**אין build pipeline.** הכל קובץ HTML אחד עם CDN imports, ועוד קובץ המודל.

---

## ארכיטקטורת ה-AR

**Pseudo-AR, לא depth-sensor AR.** אין depth אמיתי. הכל ב-2D screen space (פיקסלים, מרכז המסך = 0,0), והדרקון עצמו תלת-ממדי ומסתובב בתוך זה.

```
camera → MediaPipe → 33 landmarks (normalized 0-1 of the camera frame)
                         ↓
         map through object-fit: cover (+ mirror for the front camera)
                         ↓
   person = head circle (eye→mouth × 1.5) ∪ box around visible body points (+BODY_PAD)
                         ↓
   pick next spot in free space around the person → curved path → hover → …
   every ATTACK_EVERY stops: attack spot beside the face → freeze → fire → fly on
                         ↓
   facing: yaw along the path / toward the person / profile when firing / back when crossing
           pitch toward the face; lean into turns
                         ↓
   the dragon's real on-screen outline (animated vertices) is kept inside the edge limit
```

יחידת המידות היא **הצלע הקצרה של המסך** (U) — בטלפון לאורך זה הרוחב, כמו בסימולציה.

---

## State Machine של הדרקון

```
[WANDER]    →  הגיע לנקודה                          →  [HOVER]
[HOVER]     →  נגמר הזמן (או האדם התקרב אליו)        →  [WANDER] לנקודה הבאה,
                                                       או כל ATTACK_EVERY עצירות → [APPROACH]
[APPROACH]  →  הגיע לנקודת התקיפה ליד הפנים          →  [WINDUP]   (crossfade Fly → FireBreath)
[WINDUP]    →  FireBreath הגיע לפריים FIRE_SPAWN_T   →  [BREATH]   (האש מתחילה בפריים 24)
[BREATH]    →  FIRE_STOP_FRAME + BREATH שניות        →  [WANDER]   (crossfade חזרה ל-Fly)
any attack  →  אין פנים > 400ms                     →  [WANDER] סביב מרכז המסך
```

---

## מה עובד היום

- [x] בחירת מצלמה (אחורית/קדמית) במסך פתיחה; מראה רק לקדמית
- [x] MediaPipe Pose — ראש + כל נקודות הגוף הנראות → צורת האדם
- [x] חגיגה סביב האדם בשטח הריק, מסלולים מעוגלים, חציה מהירה מעל האדם
- [x] התקפה מהצד של הפנים, בפרופיל, עם האף על הפנים (yaw + pitch)
- [x] גודל קבוע אחד (`DRAGON_SIZE`)
- [x] גבולות מסך מדויקים — נמדדים מהקודקודים המונפשים של המודל כל פריים
- [x] **אש (v4):** שחזור של האש מהסרטון של האנימטור — כדורי low-poly, לבן → צהוב → כתום, bloom, אור פה, מכוונת לפנים; מסונכרנת לפריימים של `FireBreath`
- [x] ביטול התקפה כשהפנים נעלמות; חגיגה סביב מרכז המסך בלי פנים
- [x] תנועה בלתי-תלויה בקצב פריימים; עמיד לפריים באורך 0
- [x] **Debug mode** — פאנל חי, 30 סליידרים, gizmos. נגיעה במסך / D להצגה. פירוט: [DEBUG.md](DEBUG.md)

---

## מה הבא

- [ ] **לאמת רישיון** של המודל הבסיסי לפני שימוש בסרט בפועל
- [ ] **בדיקה עם מצלמה אמיתית** — כיוונון הערכים על הסט (ראו AGENTS.md)
- [ ] **עבודה בלי אינטרנט** — לארוז את הספריות מקומית + service worker, ו-"Add to Home Screen"
- [ ] **UI** בסגנון Snapchat — frame, כפתורים, font

---

## איך מריצים

**מקומית:** שרת סטטי בתיקיית הפרויקט (`npx serve -l 5173 .`) ואז `http://localhost:5173/?debug=1`.

**בטלפון:** גוררים ל-netlify.com/drop תיקייה שיש בה `index.html` ו-`3DAssets/` — **את כל התיקייה**, לא רק את `index.html`, אחרת המודל לא ייטען. לא לגרור את תיקיית הפרויקט כולה: יש בה מדיה כבדה שלא בגיט. פותחים את הכתובת ב-Safari ובוחרים מצלמה. `?cam=front` / `?cam=back` מדלגים על מסך הבחירה.

**לא יעבוד מ-file:// מקומי** — getUserMedia דורש HTTPS (או localhost).

### גרסאות

כל גרסה היא commit בגיט עם תגית. התיקיות הישנות (`netify Deploy…`) כבר לא בשימוש.
- `filter-v1` — הגרסה הראשונה
- `filter-v2` — בחירת מצלמה + נגיעה לפאנל
- `filter-v3` — ההתנהגות החדשה (circling)
- `filter-v3.1` — ברירות מחדל מכוונות + סיבוב הדרגתי לתנוחת היעד
- `filter-v4` — האש של האנימטור

גרסאות מסלול הפוסט מתויגות `post-v1` … `post-v5.2`, והתיאור שלהן ב-`Post Production Route/VERSIONS.md`.

---

## הערות לפיתוח

- **iOS Safari quirk:** `playsinline` + `muted` חובה על ה-video element
- **MediaPipe landmarks:** `0-10` ראש, `11-32` גוף. רק נקודות עם visibility ≥ 0.5 נחשבות חלק מהגוף
- **Mirror + crop:** המצלמה הקדמית מוצגת הפוכה ב-CSS, והוידאו ב-`object-fit: cover`. המיפוי מתחשב בשניהם
- **Performance:** `modelComplexity: 1` — אפשר לרדת ל-`0` אם יש lag על מכשיר ישן
- **GLTF gotchas** (מפורט ב-[DEBUG.md](DEBUG.md)): `KHR_materials_pbrSpecularGlossiness` לא נתמך, metalness/roughness ברירת מחדל נראה שחור, bounding box צריך `updateMatrixWorld(true)`, וה-bounding box של rest pose גדול בהרבה מהדרקון בזמן תעופה
