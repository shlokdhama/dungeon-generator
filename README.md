# Procedural Dungeon Generator

An exploration of procedural environment generation using Binary Space Partitioning (BSP) and stochastic modelling.

## Research Question

How can recursive spatial partitioning and probabilistic methods be combined to generate diverse, structurally coherent and connected dungeon layouts?

## Hypotheses

- **H1:** BSP produces more spatially organised layouts than unconstrained random room placement.
- **H2:** Using probability distributions (particularly normal distributions) for room dimensions introduces controlled variation in generated layouts.
- **H3:** Combining spatial constraints with corridor generation can produce diverse yet fully connected environments.

## Approach

The project explores:
1. Recursive subdivision of a 2D grid using Binary Space Partitioning.
2. Generating rooms within leaf regions with probabilistically determined dimensions.
3. Connecting rooms through corridors to establish navigable layouts.
4. Evaluating generated layouts based on connectivity, room distribution and structural diversity.

## Future Directions

- Graph-based dungeon representation and analysis.
- Three-dimensional environment generation.
- Agent-based navigation and pathfinding.
- User-guided procedural generation.

**Status:** Ongoing

**Technologies:** Python
