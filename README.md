# Neon Drift – Night Loop

A browser multiplayer drift racer: Three.js graphics, WebRTC peer-to-peer multiplayer (via PeerJS), and an optional car body you build in Blender.

## Run it

WebRTC and the GLB loader need a real web server (not `file://`):

```bash
cd neon-drift
npx serve .          # or: python3 -m http.server 8080
```

Open the URL it prints. To play over the internet, host the folder on any static host (GitHub Pages, Netlify, Vercel, itch.io). HTTPS is required there.

## Multiplayer

1. One player picks a name and colour, then clicks **Host room**. A 5-letter room code appears at the top.
2. Friends type the code and click **Join**.
3. The host presses **Enter** (or **Start race**). Everyone lines up on the grid, there's a 3-2-1 countdown, and then it's 3 laps.
4. Results show finish time and drift score. The host can start a rematch.

Under the hood it's a star topology: every client connects to the host over a WebRTC data channel, and the host relays each car's state (20 updates a second) to everyone else. Remote cars are smoothed with interpolation plus velocity extrapolation. Signalling uses the free public PeerJS server. For production, run your own with `npx peerjs --port 9000` and pass `{host, port, path}` in `newPeer()`.

## Controls

| Key | Action |
|---|---|
| W / ↑ | Throttle |
| S / ↓ | Brake / reverse |
| A D / ← → | Steer |
| Space / Shift | Handbrake (start a drift) |
| R | Reset to track |
| C | Camera: chase / far / hood |
| Enter | Start race (host or solo) |

On phones, touch buttons appear automatically.

**How to drift:** get above about 45 km/h, steer into the corner, tap Space to kick the rear out, then keep throttle on and counter-steer. Points come from slip angle × speed. Hold a drift longer to build the combo up to x5. Hitting a wall loses the drift you're holding.

## Blender car

```bash
blender --background --python blender/make_car.py
```

This writes `car.glb` next to `index.html`. The game loads it automatically and uses it in place of the built-in car. You can model your own car instead. Point the front toward Blender **-Y**, leave the wheels off (the game adds them), and name the paint material **Body** so it takes each player's colour.

## Tuning

At the top of the module script:
- `LAPS` – race length
- `ROAD_W` – half-width of the road
- `ctrl` – track control points (x, z). Change these for a new circuit.
- `physics()` – grip values (`9` normal, `1.6–2.6` drifting, `0.9` handbrake), engine force `26`, top speed `MAX`.
