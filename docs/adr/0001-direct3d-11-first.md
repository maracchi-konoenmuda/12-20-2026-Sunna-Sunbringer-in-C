# Direct3D 11 first, other graphics interfaces later

The project was first meant to use Vulkan. The owner decided on 2026-12-20 to build for Windows first with Direct3D 11 and HLSL,
as the 12-05 Robin Rebuild does, and to add other graphics interfaces once everything works on this machine.

## Considered options

- **Vulkan from the start**: reaches Linux and Android directly, but not browsers, and there is no working Vulkan renderer in either Robin to learn from.
- **Direct3D 11 first**: the 12-05 renderer is already C with Direct3D 11, and the game's compiled effect programs, as the 12-10 Robin packs them,
  are in the format Direct3D 11 takes.

## Consequences

- Drawing stays behind an interface of our own, so that another graphics interface can be added without touching how the characters move.
- The game's compiled effect programs will need translating for any other graphics interface.
