# Dragon AR

<img src="docs/img/live.jpg" alt="The live app with the film's camera interface" width="300" align="right">

**The problem.** A director needed an AR dragon filter as a prop for a film.

**The solution.** Two ways to get there:

- 🔴 A **live web app** that runs in the phone's browser during the take.
- 🟡 A **post-production pipeline** that lets a director who isn't an animator control every beat of the action.

**Try it on your phone:** [dragon-ar-prod.netlify.app](https://dragon-ar-prod.netlify.app)

<br clear="right">

---

## 01 · The live web app

Everything runs in the phone's browser. No install, just a link added to the home screen.

```mermaid
flowchart LR
  A["<b>Camera</b><br/>getUserMedia"] --> B["<b>Body tracking</b><br/>MediaPipe Tasks<br/>in a Web Worker"]
  B --> C["<b>Behaviour</b><br/>JavaScript<br/>state machine"]
  C --> D["<b>Rendering</b><br/>three.js / WebGL<br/>animator's glTF"]
  D --> E["<b>Delivery</b><br/>PWA, Netlify"]
  classDef live stroke:#e5243b,stroke-width:2px;
  class A,B,C,D,E live;
```

<img src="docs/img/panel.jpg" alt="Debug build sliders" width="220" align="left">

### A debug build with every parameter

Each behaviour is a slider with a plain name: speed, how close it circles, how often it attacks. We tune it on the phone, on location.

The production build ships the chosen values and none of the debug UI.

<br clear="left">

### Tests that found the slowdown

On real phones the dragon stuttered. A performance readout in the debug build showed that body tracking was blocking the drawing. Moving it into a Web Worker fixed it.

| Frames per second | Before | With the worker |
|---|---:|---:|
| Android phone | 11–16 | **80+** |
| iPad | ≈48 | **60** |

---

## 02 · The post-production pipeline

*How can a film director direct an animation in detail without learning any new tools?*

For shots where the phone's frame fills the cinema screen, every beat is directed by hand.

```mermaid
flowchart LR
  A["<b>iPhone footage</b><br/>25 fps"] --> B["<b>Camera solve</b><br/>where the phone<br/>looked, per frame"]
  B --> C["<b>Director tool</b><br/>a web app"]
  C --> D["<b>Blender</b><br/>scene built<br/>from her file"]
  D --> E["<b>Alpha layer</b><br/>to After Effects"]
  classDef post stroke:#f2b632,stroke-width:2px;
  class A,B,C,D,E post;
```

![The director tool](docs/img/director.jpg)

*The director tool: place the dragon on the footage, mark where it breathes fire, aim the fire. No Blender needed.*

<img src="docs/img/post.jpg" alt="Post render" width="200" align="right">

### How I work with AI

Claude Code is my daily driver. Through MCP servers it works directly in the project's tools, like Blender, Netlify and our docs, and I use it to solve problems in fields I hadn't worked in before: computer vision, camera tracking, video pipelines.

I run several sessions in parallel, each with its own area and a shared project memory. The decisions stay with me: what to build, what's good enough, and what a test result means.

*Right: the dragon stays fixed in the street as the phone moves.*

<br clear="right">

---

## In this repository

| Path | What it is |
|---|---|
| `index.html`, `pose-worker.js` | The live web app (one file for both the debug and the production build) |
| `make_deploy.py` | Builds a deploy folder; `--prod` for the production build |
| `Post Production Route/` | The post pipeline: director tools, tracking, camera solve, Blender build scripts |
| [`AGENTS.md`](AGENTS.md) | Working notes for AI sessions (and people) picking up the project |
| [`PROJECT-NOTES.md`](PROJECT-NOTES.md), [`FLOW.md`](FLOW.md), [`DEBUG.md`](DEBUG.md) | Earlier notes, in Hebrew: how the filter behaves and how to tune it |
