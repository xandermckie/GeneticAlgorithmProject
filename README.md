# GA461: Genetic Algorithm Schedule Builder

A small genetic algorithm that builds a weekly schedule for the Seminar Learning Association (SLA). It assigns every activity a room, a start time, and a facilitator, then scores the result against a set of rules. The program keeps breeding better schedules until the scores stop improving.

<p align="center">
  <img src="docs/media/demo.gif" alt="Fitness climbing over 124 generations while the best schedule updates below the chart" width="760">
</p>

The clip is one full run. 250 random schedules start out bad, the worst one scoring -9.4. After 124 generations the best one scores 14.80, and the schedule under the chart is the answer.

## Quick start

```bash
git clone https://github.com/xandermckie/GeneticAlgorithmProject.git
cd GeneticAlgorithmProject
python ga.py ui
```

No packages to install. Press **Run** in the window. For terminal output only, use `python ga.py`.

If you only read one section, read [How it works](#how-it-works). It explains the algorithm with dog breeding.

The whole project is one Python file, `ga.py`, which uses only the standard library. The `ui` mode also uses `tkinter`, which ships with most Python installs.

## Files

| File | What it is |
| --- | --- |
| `ga.py` | The scheduler, the self-checks, the command-line run, and the optional window. |
| `schedule.txt` | The most recent schedule the program wrote. It is overwritten on each run. |
| `demo.mp4` | A screen recording of the program running. |
| `docs/media/` | The images on this page. |
| `.gitignore` | Keeps Python cache files out of the repo. |

## Demo video

The full seven-minute walkthrough, with narration: [demo.mp4](demo.mp4)

## Requirements

- Python 3 (tested with Python 3.13)
- No third-party packages
- `tkinter` only if you want the window (`python ga.py ui`)

## Running it

Run the command-line version:

```bash
python ga.py
```

This does four things in order:

1. Runs the self-checks. If any check fails, the program stops with an error.
2. Runs the genetic algorithm and prints one line per generation.
3. Prints the best schedule it found.
4. Prints an ASCII chart of best, average, and worst fitness, then writes the schedule to `schedule.txt`.

Run the window version:

```bash
python ga.py ui
```

The window lets you:

- Choose **Both offspring** or **One offspring** for how children are made each generation.
- Sort the schedule **By time** or **By activity**.
- Show **All activities** or just the **First 6**.
- Set the population size (minimum 250) and the starting mutation rate, then press **Run**.
- Change the mutation rate while the run is going with **Apply**. The change takes effect on the next generation.
- Press **Stop** to end the run early. The best schedule so far is saved to `schedule.txt`.

## The problem

There are 11 activities: two sections each of SLA 101 and SLA 191, plus SLA 201, 291, 303, 304, 394, 449, and 451. Each one needs three things:

- **A room** from nine rooms with different capacities
- **A time** from 10 AM to 3 PM, one slot per hour
- **A facilitator** from ten people

A schedule is only good if it fits the rules. For example, the room should hold the class without being much larger than it needs to be, the two SLA 101 sections should not run at the same hour, and no facilitator should have too many or too few activities in one day.

## How it works

### The analogy: breeding better schedules

Think of a dog breeder who wants faster dogs. They start with 250 random dogs, keep the fastest ones, mate them, and repeat. Over time the average dog gets faster. Sometimes a random change, a mutation, creates a trait nobody had before. This program does the same thing with schedules.

| Biology | This program |
| --- | --- |
| A dog | A schedule: 11 activities, each with a room, time, and facilitator |
| How fast a dog is | Its **fitness** score, where higher is better |
| Parents mate | Two schedules are cut at a random point and the halves swap |
| Random mutation | Each room, time, or facilitator has a small chance to change to a random new value |
| Keep the best dog | The best schedule is copied unchanged into the next generation |

### Scoring a schedule (fitness)

Each schedule gets one number. The program adds points and subtracts points for each rule:

- **Facilitator preference.** A preferred facilitator earns +0.5, a listed but non-preferred one earns +0.2, and anyone else costs -0.1. The preferred list is only used for scoring, never to pick a facilitator.
- **Room size.** A room that is too small costs -0.5. A room more than three times the class size costs -0.4. A room more than 1.5 times the class size costs -0.2. A good fit earns +0.3.
- **Room clashes.** Two activities in the same room at the same time cost -0.5.
- **Facilitator load.** A facilitator alone in an hour earns +0.2. Double-booked costs -0.2. More than four activities in a day costs -0.5. Fewer than three costs -0.4, except Tyler, who is only penalized below two.
- **Section spacing.** The two SLA 101 sections (and the two SLA 191 sections) get +0.5 if they are more than four hours apart, and -0.5 if they meet at the same hour.
- **Cross-course timing.** An SLA 191 and an SLA 101 section back to back earn +0.5, or +0.1 when the walk between Roman or Beach rooms and other rooms is involved. One hour apart with no back-to-back walk earns +0.25, and the same hour costs -0.25.
- **Same facilitator back to back.** A facilitator with two activities in consecutive hours earns +0.5, minus 0.4 if the rooms are on opposite sides of campus.

The score is the sum of all of these. Higher is better.

### One generation

1. **Score.** Every schedule in the population gets a fitness score.
2. **Pick parents.** Parents are chosen at random, but better schedules are more likely to be picked. The program uses a softmax, which turns scores into weights, so the best schedules are chosen more often without the weakest ones being shut out completely.
3. **Cross.** Two parents are cut at one random point. Each child takes the front of one parent and the back of the other.
4. **Mutate.** Each room, time, and facilitator in a child has a chance, set by the mutation rate, to be replaced with a random new value.
5. **Keep the best.** The top schedule from the last generation is copied unchanged into the new population, so the program never loses its best result.

### When it stops

- The program runs at least 100 generations.
- If the average fitness improves by less than 1% for five generations in a row, the mutation rate is cut in half. This lets the search settle down and fine-tune.
- The mutation rate can be cut up to four times. After that, if the improvement is still under 1%, the program stops.
- The hard limit is 400 generations.

In the sample run included in `schedule.txt`, the program stopped after about 126 generations with a best fitness of 14.50.

## Settings

These are at the top of `ga.py`:

| Name | Value | Meaning |
| --- | --- | --- |
| `POP` | 250 | Default and minimum population size |
| `MUT_START` | 0.01 | Starting mutation rate |
| `MIN_GENS` | 100 | Earliest a run can stop |
| `MAX_GENS` | 400 | Hard stop |
| `STALL_NEED` | 5 | Flat generations in a row before mutation is cut |
| `MAX_HALVES` | 4 | How many times mutation can be cut before stopping |

Room sizes, facilitator lists, and the activity table (`INFO`) are also in `ga.py`. Edit them there to change the problem.

## Self-checks

Every run starts with `self_check()`. It makes small, hand-built schedules and checks that the scoring matches the rules, for example that a preferred facilitator is worth exactly 0.3 more than a listed one. It also checks the controls: population must be at least 250, mutation must be above 0, and the schedule printout is sorted correctly.

If you change a rule, update the matching check or the program will stop with an error.

## Project status

This is a student project. The code is written for clarity, and the population of 250 keeps each run small.
