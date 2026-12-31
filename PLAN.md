# Danger Close: baton plan

Each baton is one leg of the relay. A chat picks it up, finishes it, proves it works, updates `STATUS.md`, and passes it on.

## 1. The game

You are the overseer of a military force retaking an infected city. From above you position groups, give orders and call in support. At any moment you can drop into one of your people or vehicles and fight in first person: a rifleman, the sergeant, a tank. Then you pull back out, or jump straight to another group.

**The moment the game is built around:** Group A is being overrun at the four-way intersection. You are fighting there as the sergeant. You pull up to the overseer view, see Group B two blocks east with a tank, drop into the tank, and hit the horde from the side. The pressure on Group A eases because the zombies you killed are really gone. When you return to Group A, the bodies, the burning cars and the hole you put in the diner are exactly where you left them.

### Decided by Nathan
- Overseer view from above, plus first-person control of any group member or vehicle.
- What you do in first person changes the overseer's battle, and the reverse.
- Bombers and an AC-130.
- Soldiers, guns, zombies and buildings must look far more realistic than the mockups.
- All five mockups stay in the plan.
- It must not look like a Project Zomboid copy.

### Starting assumptions, easy to change
- Single player. PC first, aiming for Steam.
- Soldiers who die stay dead. Destroyed buildings stay destroyed.
- Support is earned by saving people and buildings.
- The battle never pauses while you are in first person. The overseer view can pause or slow down.

## 2. The mockups

Use these for camera, layout, mood, lighting and HUD. **Do not copy their character, gun or building quality.** Section 5 sets that.

### 1. On the street
![Squad holding an intersection at night](mockups/1-on-the-street.png)
- **Keep:** the high camera, the light from fire, flares and streetlamps, the readable squad line, the radio list, the bomb countdown at the target.
- **Change:** this is now the overseer view. Add group selection, orders and a take-control button. The rifle ammo box appears only in first person.

### 2. Bombing run
![Bombs landing close to the squad](mockups/2-bombing-run.png)
- **Keep:** a line of blasts at different ages, the danger-close warning, damage shown on the building you are about to lose.
- **Change:** the jet needs a real model and speed. The blast needs a pressure wave, dust, and a building that actually breaks.

### 3. AC-130 gunner view
![Thermal camera from above](mockups/3-ac130-gunner.png)
- **Keep:** white-hot thermal look, three guns, time left overhead, boxes on friendlies and civilians.
- **Change:** people need human shapes and movement, even as white silhouettes.

### 4. The morning after
![The intersection in daylight with craters and ruins](mockups/4-morning-after.png)
- **Keep:** the same place in daylight, showing the damage from the actual battle, with short tags for what was saved and lost.
- **Change:** it must be built from the real battle's saved state, never a prepared scene.

### 5. Through the soldier's eyes
![First-person view over a rifle](mockups/5-soldier-first-person.png)
- **Keep:** the composition, the sandbag line, squadmates firing beside you, the gunship working down the street, the small HUD.
- **Replace completely:** people made of capsules, blank faces, the block backpack floating on the soldier's back, the blocky rifle, the arm that is just a tube, flat window glass, clean brick, and plain yellow rectangles for lit rooms.

`reference-code/` holds the code that drew these scenes. Reuse ideas from its street layout, smoke, explosions, thermal look and camera angles. Do not ship its people, guns or buildings.

## 3. How switching works

### One battle, two cameras
```
            orders                        direct control
Overseer  ----------->  THE SIMULATION  <-----------  First person
camera    <-----------  (one world)     ----------->  camera
             sees                            sees
```

- The simulation runs at a fixed 30 steps a second and owns everything true: positions, health, ammo, noise, fires, wall damage, deaths.
- Cameras, models, sound and HUD only read from it.
- Every unit has a **driver**: either its AI following orders, or the player. Taking control changes the driver. It changes nothing else about the unit.
- Every zombie in the active district is an individual with an ID, in both views. No turning a crowd into a number because it is off screen.
- Bullets, blasts and tank shells use the same damage code no matter who fired.

### Taking control
1. Select a group. Its members show as a row: sergeant, riflemen, machine gunner, medic, vehicle.
2. Pick one, or press the take-control key for the sergeant.
3. The camera drops from the overseer view to that unit's eyes in about 0.7 seconds, with no loading screen. The battle keeps running.
4. On leaving, the unit goes back to its last order. If that order no longer makes sense, it holds and defends.
5. If you die in first person, the camera pulls up to the overseer view. That soldier is dead for good.

### What each role gives you
| You take over | You can | You give up |
|---|---|---|
| Rifleman | Aim, throw grenades, build and repair cover | Giving orders |
| Sergeant | Everything above, plus order the squad and use the radio | Firepower |
| Machine gunner | Hold a street, slow the horde | Speed |
| Tank | Main gun, machine gun, crush cars, break walls | Sight up close; the noise draws a crowd |
| AC-130 gunner | Three guns from above, for a short time | Precision near your own people |

### Making both views worth using
- First person is stronger per soldier but you only see what that soldier sees.
- The overseer sees the whole district but the AI fights at average skill.
- While you are in first person, other groups can call you: "Group B, east side, we are getting overrun." One key jumps to them.
- AI groups must survive a reasonable fight alone. Switching should feel like a smart move, not babysitting.

### Starting controls
| Action | Overseer | First person |
|---|---|---|
| Move | WASD or screen edge | WASD |
| Select group | 1 to 9, or click | 1 to 9 jumps to that group |
| Order | Right click: move, attack, hold, fall back | Sergeant: hold Q for the order wheel |
| Take control or leave | F | F |
| Next person in the group | Tab | Tab |
| Radio | R | Hold R |
| Pause or slow | Space | Not available |

## 4. Technology

**Default: Three.js with TypeScript, using its WebGPU renderer, wrapped as a desktop app later.** The mockups were made in Three.js, everything is plain code, and it runs on both of Nathan's computers for testing.

This is a default, not a promise. Realistic people in first person plus a large horde is hard in any browser-based renderer. So:

- Keep the simulation in its own folder with **no graphics code in it**. It must run and be tested with no window open.
- Baton 1 is a look test. If a good soldier model still looks poor close up after lighting and materials are done properly, stop and recommend moving the visuals to Unreal Engine 5. **Nathan decides.** Do this before building content.
- Pin the Three.js version. Check its current documentation before using WebGPU features.

**Speed targets**
| Test | Target |
|---|---|
| Omen laptop (RTX 3070 Ti), 1080p, 300 active zombies, 24 soldiers, 1 tank | 60 fps |
| Same machine, 600 zombies | 45 fps or better |
| M1 MacBook Pro, low settings, 150 zombies | 30 fps |
| Switching views | No freeze longer than 50 ms |

Build performance measuring in from the start: a key that shows frame time, draw calls, zombie count and simulation time.

**Suggested folders:** `sim/`, `view-overseer/`, `view-firstperson/`, `characters/`, `weapons/`, `buildings/`, `effects/`, `ui/`, `audio/`, `tests/`, `tools/`.

## 5. Making it look good

This is half the project. **Realistic people and guns should not be modeled out of code shapes.** That is exactly why the mockup soldiers look like mannequins. Use proper sculpted, textured, rigged models, then make them fit together with shared lighting, dirt and color.

### Where art comes from, in order
1. **Free with clear rights.** Poly Haven for photo-scanned surfaces, skies and props (public domain). ambientCG for more surfaces; confirm its license on the site. Mixamo for rigging and human motion; Adobe allows use in games but not handing out the raw files, so keep them out of any public repo.
2. **Paid packs.** Fab and similar stores for soldiers, zombies, guns and a tank. Check that each item's license allows use outside Unreal and that it comes in a format we can convert. Bring Nathan two or three options with prices and pictures. **He buys, never you.**
3. **Made in Blender by script.** Good for buildings, sandbags, barriers, rubble, attachments and level-of-detail versions. Not for faces or hands.

Convert to glTF. Compress textures. Log everything in `ASSETS.md`.

### Soldiers
- Real human proportions. About 25,000 to 40,000 triangles up close, stepping down to about 1,500 from the overseer camera.
- Separate pieces: helmet with cover and strap, plate carrier with pouches, pack that sits on straps, gloves, knee pads, boots, radio with antenna.
- At least 6 faces, several skin tones, men and women, and mixed gear so a squad is never clones.
- Cloth shows weave, folds, sweat, dust and mud. Skin has pores and slight light-through at the ears and nose. Eyes are wet and look at things.
- Motion: idle, walk, run, crouch, aim up and down, fire, reload, throw, hit, fall, drag a wounded friend. Feet plant without sliding. The off hand stays on the gun.
- First-person arms are a separate, higher-detail model with real sleeves and gloves.

### Guns
- About 15,000 to 30,000 triangles in first person, with 4K textures. Lighter versions for other soldiers.
- Rounded edges that catch light, screws, pins, seams, rail slots, engraved fictional markings, worn metal at the edges, oil and dust in the corners.
- Working parts: bolt cycles, casing ejects, magazine comes out, trigger moves, the sight has real glass and a correct dot.
- Each shot has recoil, a brief varied flash, light on nearby surfaces, smoke and heat shimmer. No permanent fireball on the barrel.
- Start with one excellent rifle. Then the machine gun, pistol, shotgun and launcher.
- **Fictional designs only.** Take the general engineering of modern rifles and make our own.

### Zombies
- They are people first: at least 8 bodies of different age, build and sex, 12 or more heads, and mixed clothing for a real town (mechanic, nurse, office worker, jogger, police, soldier).
- Three stages of decay. Pale mottled skin, dark veins, cloudy eyes, dried blood, torn cloth that moves.
- Damage shows where they are hit. Limbs can be disabled, and legs lost means crawling.
- Motion sells them more than detail does. At least 8 walks with limps, drags and twitches, plus run, reach, climb over cars, stumble, pile against barriers and fall. Start each at a random point so no two march in step.
- Up close: about 20,000 triangles with full bones. Middle distance: about 4,000. Overseer distance: about 800, animated on the graphics card. Hide the change between them.

### Buildings
- Built from a modular kit: brick walls, corners, windows, doors, shop fronts, cornices, roofs, fire escapes.
- Real depth: windows set back into the wall, frames, glass that reflects the sky, curtains and blinds. Rooms behind glass use a room-illusion shader; enterable buildings have real rooms.
- Photo-scanned brick, concrete and tar with large-scale variation, so nothing visibly repeats.
- Weathering that makes sense: rain streaks under sills, soot over fires, rust below metal, grime at street level, faded signs, broken panes, posters.
- Streets get potholes, patches, curbs with chips, drains, puddles, leaves, trash, and tire marks.
- **Damage in three steps:** intact, broken (holes, missing floors, exposed beams), collapsed. Broken edges show brick, plaster and rebar. Holes made in one view exist in the other, and zombies can walk through them.

### Light, air and camera
- Real sky lighting, soft contact shadows, reflections on wet ground, volumetric light in smoke and fog.
- Night has cool moonlight against warm fire and lamps. Keep faces and enemies readable.
- Film-like color, slight grain, mild lens effects. Let players turn these off. No heavy blur.
- Smoke is lit by the fire inside it and moves with wind and blasts.
- Same time, same weather and same lights in both views.

### Look checks
Set up fixed cameras and save a picture from each after every visual change:

1. Soldier's face and chest at 1.5 m
2. First-person rifle, idle and firing
3. Zombie at 2 m in daylight and at night
4. Building corner from the street at 5 m
5. The view of mockup 5
6. The view of mockup 1
7. The view of mockup 3

A picture passes only if all are true:
- No visible capsules, boxes or tubes standing in for body parts.
- Nothing floats or pokes through anything else.
- Materials read correctly with no label: cloth, skin, metal, brick, glass.
- No repeated faces side by side.
- It still looks right in plain daylight. Darkness must not be hiding weak models.

Judge honestly, write down the three worst things in each picture, and fix them before showing Nathan.

## 6. The batons

### Baton 0: Set up
Repo, build, test runner, fixed cameras, performance display, folders, screenshot tool.
**Done when:** one command starts the game, one runs the tests, one saves all look-check pictures.

### Baton 1: Two proofs, side by side
Run as two independent lanes.

**Lane A, the look:** one finished soldier, one finished rifle in first-person hands, one finished zombie, one finished building corner, in day and night light. Nothing else.

**Lane B, the switch:** gray boxes only. Four-way intersection, two groups, 50 zombies. Give orders from above, drop into any soldier, shoot, leave, jump to the other group.

**Done when:** Lane A passes look checks 1 to 5. Lane B passes tests 1 to 6 in section 7.
**Nathan decides:** does it look good enough, is switching fun, and do we stay with Three.js?

### Baton 2: The horde
Hundreds of zombies with crowd movement, noise attraction, piling at barriers, and the three detail levels.
**Done when:** the 300-zombie speed target is met with finished models, not boxes.

### Baton 3: The squad
Soldier AI that takes cover, reloads, covers friends, retreats and calls for help. Sergeant order wheel. Named soldiers with permanent death. Noise and ammo.
**Done when:** a group holds the intersection alone for 3 minutes on normal difficulty, and loses if badly placed.

### Baton 4: The intersection, finished
Replace every gray box with finished art. This is the showcase level: mockups 1 and 5 for real.
**Done when:** all look checks pass from both views at target speed. **Nathan decides.**

### Baton 5: The tank and the flank
One fictional tank, usable by AI or player, with interior sight, main gun, machine gun, crushing cars and breaking walls.
**Done when:** the flanking story in section 1 can be played start to finish.

### Baton 6: Air support
Mortars, bombing run, supply drop and medevac, then the AC-130 gunner view. Target marking from the ground and from above. Friendly fire is on.
**Done when:** mockups 2 and 3 exist as real moments seen correctly from both views.

### Baton 7: Lasting damage and the morning after
Three-step building damage, fires, craters, civilians, results screen built from the saved battle.
**Done when:** save, quit and reload returns the same holes, bodies and survivors, and mockup 4 is generated from a real battle.

### Baton 8: A full mission and a short campaign
Three connected districts, earning support, choosing the next block, difficulty, first-time teaching that shows switching in the first two minutes.
**Done when:** a new player can play an hour with no help from us.

### Baton 9: Ship it
Sound and music pass, settings, key rebinding, controller, accessibility, desktop build, Steam page. Check Steam's current rules on AI-made content and mature content.
**Nothing is published until Nathan says "publish."**

### Lanes for parallel agents
After Baton 1 these can run at once without collisions:

| Lane | Owns |
|---|---|
| Simulation and AI | `sim/`, `tests/` |
| Characters | `characters/` |
| Weapons and vehicles | `weapons/` |
| Buildings and streets | `buildings/` |
| Effects and lighting | `effects/` |
| Views and menus | `view-overseer/`, `view-firstperson/`, `ui/` |
| Checker | Runs tests and look checks, reviews others' work, writes no features |

Lanes agree on shared data shapes first. One agent merges.

## 7. Tests that prove both views are one battle

Automate these. Run them on every change to the simulation.

1. Kill zombie #17 in first person. It is dead in the overseer view, in the same spot.
2. Fire 12 rounds as a rifleman, leave, come back. The ammo is still down by 12.
3. Switch views 100 times in a fight. No unit moves, heals, reloads or disappears because of a switch.
4. Order Group B to move, then fight as Group A. Group B arrives on its own.
5. Die in first person. The soldier is dead in the overseer view and the group is one short.
6. Take over a soldier behind cover from above. In first person that cover is in front of you and stops the same shots.
7. Blow a hole in a wall with the tank. Zombies and soldiers can use it, in both views, after a reload too.
8. Kill the flanking half of a horde from the side. Measured pressure on Group A drops.
9. Run the same battle twice with the same seed and recorded inputs. The result is the same.

## 8. Biggest risks

| Risk | What we do about it |
|---|---|
| People still look fake up close | Prove it in Baton 1 with one soldier before making twenty |
| Horde is too slow with real models | Test with finished models in Baton 2, not boxes |
| Art packs do not match each other | One dirt, color and lighting treatment over everything |
| It turns into two half-finished games | One simulation, one level, until Baton 5 |
| Switching is annoying | AI groups must hold on their own; alerts must be rare and true |
| Too big to finish | Batons 0 to 5 alone are a strong demo. Everything after is extra |

## 9. First message for Claude Code

> Read CLAUDE.md, STATUS.md and PLAN.md, and open all five pictures in mockups/. Tell me in a few sentences what we are building and anything in the plan you disagree with. Then do Baton 0 and start both lanes of Baton 1. Stop at the look gate and show me the pictures.
