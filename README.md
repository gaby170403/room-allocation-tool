# University Room Allocation Tool

My final project for the course Python for Scientists and Engineers (Py4Sci).

By Gabriela Alfaro

## The problem

At a university it is not easy to give the right room to each class. Sometimes a seminar
with 20 students is in a lecture hall for 150 people, and a big course is in a room that
is too small. Sometimes a class is in another faculty's building, so the students have to
walk across the campus. And sometimes two classes get the same room at the same time.

## How it works

Each faculty has already decided the day, the start time and the length of its courses.
My program does not change this. It only chooses the room for each course:

- The room must be the right type (lecture, seminar or lab) and have enough seats.
- The room must be free for the whole course, based on the course duration.
- First it looks in the course's own faculty building. If there is no free room there,
  it looks in the Central building.
- If more than one room fits, it takes the smallest one. This way the big rooms stay
  free for the big courses.
- If no room fits, the course is marked as "unassigned".

In the app I choose a building, a day and how many seats stay free between two students:
0 in a normal week, 1 or 2 for exams. The result is a heatmap that looks like a timetable,
with the number of students in every room and hour.

The program also gets the public holidays of Germany and Bavaria from an online API and shows
a warning when a course loses classes because of a holiday. The app saves the room plan of all
courses in a CSV file, `room_plan.csv`.

## Scope

The program focuses on one job: finding a good room for every course.

- Every course keeps its own day and start time. The program only works with the rooms.
- For each room it looks at the room type, the number of seats and the free hours.

## Files

- `data/`: the input files `rooms.csv` and `courses.csv`
- `room_allocator.py`: the classes `Room`, `Course` and `RoomAllocator`
- `app.ipynb`: the notebook with the user interface
- `requirements.txt`: the libraries I use

## How to run it

The first time, install the libraries:

```
pip install -r requirements.txt
```

Then start the app:

```
voila app.ipynb
```

It also runs online on Binder:

[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/gaby170403/room-allocation-tool/main?urlpath=voila/render/app.ipynb)

## Without the app

The classes also work without the app, for example in a Python script in this folder:

```python
from room_allocator import RoomAllocator

allocator = RoomAllocator("data/rooms.csv", "data/courses.csv")
allocator.load_holidays("DE", "DE-BY", "2027-03-15", "2027-07-16")
allocator.assign_rooms(1)
print(allocator.summary(allocator.results()))
allocator.plot_heatmap("Engineering", "Mon")
allocator.export_csv()
```

This plans an exam week with one free seat between two students. It prints:

```
Public holidays loaded for DE-BY: 12
242 courses: 76 in their own building, 51 moved to Central, 115 without a room
The room plan of all courses was saved in room_plan.csv
```

and shows the heatmap of the Engineering building on Monday.
