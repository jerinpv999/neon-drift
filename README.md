# Neon Drift – Night Loop

A browser multiplayer drift racer: Three.js graphics, WebRTC peer-to-peer multiplayer (via PeerJS), and an optional car body you build in Blender.

## Run it

WebRTC and the GLB loader need a real web server (not `file://`):

```bash
cd neon-drift
npx serve .          # or: python3 -m http.server 8080
```

Open the URL it prints. Double-clicking `index.html` also works (the cars are loaded from `cars/cars.js`), but online multiplayer is more reliable from a server. To play over the internet, deploy it (see **Deploy to GitHub Pages** below) or use any static host such as Netlify or itch.io.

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
| C / V | Next / previous camera |
| B (hold) | Look back |
| Enter | Start race (host or solo) |

On phones, touch buttons appear automatically, including a CAM button.

## Camera views

**Driver views** (C / V to switch):

| View | What you see |
|---|---|
| Chase | Behind the car |
| Far chase | Further back and higher |
| Cockpit | From the driver's seat: right-hand drive, with the steering wheel, dash and roll cage |
| Hood | Over the bonnet |
| Bumper | Low, from the front bumper |
| Drift cam | A side-on camera that tracks your slide |
| Helicopter | From above |

**Audience view:** type a room code and press **Watch** instead of Join. You watch the race without a car, and the room shows how many people are watching.

| Control | Action |
|---|---|
| ◀ ▶ (or ← →) | Switch which driver you follow |
| Camera (or C / V) | Cycle the camera |
| Auto-director (or T) | Turn the automatic camera on or off |

Audience cameras:
- **TV trackside:** fixed cameras along the circuit and on the grandstand roofs, which zoom to follow the car.
- **Chase**, **Helicopter**, **Onboard** (the driver's own cockpit view) and **Drift cam**.
- **Overhead:** the whole circuit from above.
- **Free cam:** fly around with WASD, Q/E for down and up, drag the mouse to look, and hold Space to go faster.

The **auto-director** is on by default. Every 6–10 seconds it cuts to a car that's drifting, a close battle, or the leader, and picks a camera to suit.

When a driver finishes, they switch to audience view automatically and watch the others finish.

The start straight has grandstands on both sides, with a crowd that cheers harder as cars get closer, camera flashes and banners.

**How to drift:** get above about 45 km/h, steer into the corner, tap Space to kick the rear out, then keep throttle on and counter-steer. Points come from slip angle × speed. Hold a drift longer to build the combo up to x5. Hitting a wall loses the drift you're holding.

## Cars (made in Blender)

`blender/make_car.py` generates two original Japanese-sports-car-style models, `cars/kaze.glb` (a long-hood GT coupé with a big wing) and `cars/tora.glb` (a boxy 80s coupé with a ducktail). Players pick one in the menu, and the choice is shared in multiplayer. **Classic** is the lightweight built-in car.

Each car body is built from smooth subdivided panels with creased shoulder and belt lines. It has cut wheel arches with flared fenders and tinted glass you can see through to an interior: bucket seats, a dash, a right-hand-drive steering wheel and a roll cage. Other details:

- **Lights:** projector headlights with LED strips, fog lights, side markers, twin-bar tail lights and a third brake light.
- **Front:** slatted grille, carbon lip and canards, carbon hood vents and wipers.
- **Body:** door shut lines and handles, chrome window trim, mirrors on stalks, a fuel flap and a roof antenna.
- **Rear:** diffuser with fins, quad exhaust tips, plain number plates and red tow hooks.
- **Wheels:** separate tyre, multi-spoke rim, brake disc and red caliper. The game spins all four wheels and steers the front pair.

Rebuild after editing. This writes `cars/*.glb` and `cars/cars.js`, the embedded copy that lets the game run from a double-clicked file:

```bash
blender --background --python blender/make_car.py          # both cars
blender --background --python blender/make_car.py -- kaze  # one car
# no Blender installed? pip install bpy, then run the script with python
```

Design your own car by adding an entry to `MODELS` in the script: length, width, axle positions, roofline stations, ride height, wing type, spoke count and lamp style. Then add it to `CAR_MODELS` in `index.html`. Rules for a hand-modelled car:
- The front points to Blender **-Y**.
- The paint material is named **Body** so it takes each player's colour.
- The wheels are objects named `Wheel_FL/FR/RL/RR`, with the origin at the wheel centre and the axle along X.

## Deploy to GitHub Pages

1. Push this folder to a GitHub repo on the `main` branch.
2. In the repo, go to **Settings → Pages → Source** and choose **GitHub Actions**.
3. Each push runs `.github/workflows/deploy.yml`. It rebuilds the cars with headless Blender (the committed `.glb` files are used if that step fails) and publishes the game to `https://<user>.github.io/<repo>/`.

GitHub Pages serves over HTTPS, which WebRTC needs, so send friends the link and the room code.

## Tuning

At the top of the module script:
- `LAPS` – race length
- `ROAD_W` – half-width of the road
- `ctrl` – track control points (x, z). Change these for a new circuit.
- `physics()` – grip values (`9` normal, `1.6–2.6` drifting, `0.9` handbrake), engine force `26`, top speed `MAX`.
