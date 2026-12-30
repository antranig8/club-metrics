# Awards center: visual direction

**2026-12-27 · Look approved by the owner. [The page is in the application](../../frontend/src/awards.tsx)
without standings, as the owner asked. It has the approved board, month strip, chart and monthly cards with every place
empty, and the current squad on equal plates. Nobody is ranked.**
This page records the approved design and keeps its source. The [methodology](../judging-methodology.md)
decides what the awards mean. Every name, number and placing in the mockup is fictional.

## Open the mockup

From the repository root:

```powershell
python -m http.server 8791 --bind 127.0.0.1 --directory docs/awards-center/mockup
```

| File | Shows |
|---|---|
| [Main.dc.html](mockup/Main.dc.html) | The rankings page. Open <http://127.0.0.1:8791/Main.dc.html> and resize the window. |
| [Mobile.dc.html](mockup/Mobile.dc.html) | The same page, for a phone-width frame |
| [ShareRanking.dc.html](mockup/ShareRanking.dc.html), [ShareRankingTwo.dc.html](mockup/ShareRankingTwo.dc.html) | Share graphics for ranks 1–5 and 6–10, 1080 × 1350 |
| [ShareLeader.dc.html](mockup/ShareLeader.dc.html) | Share graphic for the leader, 1080 × 1920 |
| [art/](art/) | Editable shirts and rock as SVG, and the script that draws the ball |

`support.js` is a small preview runtime. Fonts load from Google Fonts, so the preview needs a
connection for the right lettering.

## Where the artwork comes from

The shirts, rock, ball and ClubMetrics mark were drawn for this project. No photo, official logo or
trophy image is used. The composition closely follows a published Ballon d'Or ranking graphic that
the owner supplied as a reference. That graphic belongs to others and is not stored here. The award
name does too, so review the name and the resemblance before showing any of this publicly as a product.

## What to call things

- **Ballon d'Or monthly rankings**: the annual award's cumulative standings, updated each month.
- **Player of the Month**: a separate award, judged only on that month's performances. Its own
  page is in the [application design](../app-design/README.md).
- **Rank 1** or **Leader** for the top place. Do not write "winner" until the annual award is final.

## What to keep

| Element | Approved form |
|---|---|
| Composition | Gold ball cropped at the top left, vertical RANKING, dark rock at the lower left, fine grid lines, navy fading to pale |
| Plates | Pointed left edge, clipped right corners, thin light border |
| Rank | Large italic serif numeral overlapping the shirt |
| Player | A flat shirt with name, number and position. No 3D figures. A gold shirt for the goalkeeper. |
| Name | The in-game name in large capitals, the most important text. The account name above it in small italics. |
| Top three | Rank 1 on a large champagne-gold plate marked Leader. Ranks 2 and 3 in silver-blue and bronze. |
| Movement | Up or down arrow with the number of places, a dash for no change, and New or Back. Direction never relies on color alone. |
| Month without an update | A single plate with the reason. The next month measures movement from the last released standings. |
| History | Standings line chart, one player highlighted, with the leader after each month below |

| Token | Value |
|---|---|
| Navy | `#0a162b`, `#11233f`, `#1d3b63` |
| Champagne gold | `#fff6df`, `#ecd2a0`, `#c99d5a` |
| Pale ground | `#f1f1ee` |
| Up, down on navy | `#8fdcb8`, `#f7a08c` |
| Up, down on pale or gold | `#0a5c40`, `#9c2c18` |
| Rankings and names | Bodoni Moda, optical size 15 so thin strokes stay visible |
| Interface | Hanken Grotesk |
| Shirts | Barlow Condensed |

The layout changes at 1080 px and 680 px of available width. Phones keep the vertical title and
drop the month-by-month figures from each plate.

## Before building it

- The [prerequisites](../judging-methodology.md#prerequisites-for-scoring) still gate any real ranking.
- The page exists in the [client](../private-app.md) and uses the plate for a month without an
  update. Standings, months, history and share graphics are not built. The mockup files are a
  visual reference, not components to ship.
- Unknown shirt numbers, positions and account names need a designed blank. The mockup always has them.
- Test long names. The longest here has nine letters.
- Share graphics are fixed designs. Exporting one from live standings is not designed yet, and
  sharing names needs the owner's governance decision.
