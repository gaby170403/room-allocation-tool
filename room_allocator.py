"""
Room allocation tool, my final project for Py4Sci.

Here I wrote the classes of my project. A Room is one room of the university,
a Course is one course of the timetable and the RoomAllocator gives every
course a room.
"""
import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests


class Room(object):
    """One room of the university. It knows its seats and when it is already booked."""

    def __init__(self, name, building, capacity, room_type):
        self.name = name
        self.building = building
        self.capacity = capacity
        self.room_type = room_type
        self.bookings = {}

    def usable_seats(self, ratio):
        """Returns how many seats I can really use.
        With ratio 0.5 only half of the seats count, for example in exam weeks."""
        return int(self.capacity * ratio)

    def fits(self, course, ratio):
        """Checks if the room is good for the course.
        The room type has to be the same and there have to be enough seats."""
        if self.room_type != course.room_type:
            return False
        if self.usable_seats(ratio) < course.students:
            return False
        return True

    def is_free(self, course):
        """Checks if the room is free for the whole course.
        If only one of the hours is taken, the room is not free."""
        for hour in course.hours():
            if (course.day, hour) in self.bookings:
                return False
        return True

    def book(self, course):
        """Books the room for the course, hour by hour."""
        for hour in course.hours():
            self.bookings[(course.day, hour)] = course.name

    def clear_bookings(self):
        """Empties the room again, so I can run the allocation one more time."""
        self.bookings = {}

    def show(self):
        """Prints the room in one line, so I can check it fast."""
        print(self.name, "|", self.building, "|", self.capacity, "seats |", self.room_type)


class Course(object):
    """One course of the timetable.
    The faculty already decided the day, the start time and how long it is."""

    def __init__(self, name, faculty, students, room_type, day, start, duration):
        self.name = name
        self.faculty = faculty
        self.students = students
        self.room_type = room_type
        self.day = day
        self.start = start
        self.duration = duration
        self.room = None
        self.status = "unassigned"

    def hours(self):
        """Turns the start time and the duration into a list of hours.
        For example "08:00" with 2 hours gives [8, 9]."""
        first_hour = int(self.start.split(":")[0])
        hours = []
        for hour in range(first_hour, first_hour + self.duration):
            hours.append(hour)
        return hours

    def show(self):
        """Prints the course in one line, so I can check it fast."""
        print(self.name, "|", self.faculty, "|", self.students, "students |",
              self.day, self.start, "|", self.duration, "h |", self.room_type)


def get_students(course):
    """Small helper for sorted(): it gives back the number of students of a course."""
    return course.students


class RoomAllocator(object):
    """Reads the rooms and the courses and gives every course the best free room."""

    def __init__(self, rooms_file, courses_file):
        self.holidays = {}
        self.ratio = 1.0
        self.load_files(rooms_file, courses_file)

    def load_files(self, rooms_file, courses_file):
        """Reads both CSV files. In the app I call it again when someone uploads new files,
        so first I empty the old rooms and courses."""
        self.rooms = []
        self.courses = []
        self.load_rooms(rooms_file)
        self.load_courses(courses_file)

    def load_rooms(self, rooms_file):
        """Reads the rooms CSV file and makes one Room for every row."""
        table = pd.read_csv(rooms_file, delimiter=",")
        for i in range(len(table)):
            row = table.iloc[i]
            room = Room(row["room"], row["building"], int(row["capacity"]), row["room_type"])
            self.rooms.append(room)

    def load_courses(self, courses_file):
        """Reads the courses CSV file and makes one Course for every row."""
        table = pd.read_csv(courses_file, delimiter=",")
        for i in range(len(table)):
            row = table.iloc[i]
            course = Course(row["course"], row["faculty"], int(row["students"]), row["room_type"],
                            row["day"], row["start"], int(row["duration"]))
            self.courses.append(course)

    def find_room(self, course, building, ratio):
        """Looks only in one building and gives back the smallest free room that fits.
        If no room is good, it gives back None."""
        best_room = None
        for room in self.rooms:
            if room.building == building and room.fits(course, ratio) and room.is_free(course):
                if best_room is None or room.capacity < best_room.capacity:
                    best_room = room
        return best_room

    def assign_rooms(self, ratio=1.0):
        """Gives every course a room. I start with the biggest courses,
        so they still find a big room."""
        self.ratio = ratio
        for room in self.rooms:
            room.clear_bookings()

        for course in sorted(self.courses, key=get_students, reverse=True):
            course.room = None
            course.status = "unassigned"

            room = self.find_room(course, course.faculty, ratio)
            if room is not None:
                course.status = "own building"
            else:
                room = self.find_room(course, "Central", ratio)
                if room is not None:
                    course.status = "to Central"

            if room is not None:
                room.book(course)
                course.room = room.name

    def results(self):
        """Puts the result of every course in a pandas table."""
        building_of = {}
        for room in self.rooms:
            building_of[room.name] = room.building
        rows = []
        for course in self.courses:
            room_name = "-"
            building = "-"
            if course.room is not None:
                room_name = course.room
                building = building_of[course.room]
            rows.append([course.name, course.faculty, course.students, course.day,
                         course.start, course.duration, building, room_name, course.status])
        columns = ["course", "faculty", "students", "day", "start", "duration", "building",
                   "room", "status"]
        return pd.DataFrame(rows, columns=columns)

    def schedule(self, building, day):
        """Gives back only the courses of one day that belong to this building:
        its own courses and the courses that got a room there."""
        table = self.results()
        same_day = table["day"] == day
        same_building = (table["faculty"] == building) | (table["building"] == building)
        return table[same_day & same_building]

    def summary(self, table):
        """Counts the courses of a results table and writes one short line about them."""
        own = len(table[table["status"] == "own building"])
        central = len(table[table["status"] == "to Central"])
        unassigned = len(table[table["status"] == "unassigned"])
        return (str(len(table)) + " courses: " + str(own) + " in their own building, " +
                str(central) + " moved to Central, " + str(unassigned) + " unassigned")

    def occupancy(self, building, day):
        """Makes a table with the rooms of one building and the hours of one day.
        Every cell says how many percent of the usable seats are taken."""
        students = {}
        for course in self.courses:
            students[course.name] = course.students
        hours = list(range(8, 18))
        room_names = []
        rows = []
        for room in self.rooms:
            if room.building == building:
                row = []
                for hour in hours:
                    percent = np.nan
                    if (day, hour) in room.bookings:
                        course_name = room.bookings[(day, hour)]
                        percent = 100 * students[course_name] / room.usable_seats(self.ratio)
                    row.append(percent)
                room_names.append(room.name)
                rows.append(row)
        columns = []
        for hour in hours:
            columns.append(str(hour) + ":00")
        return pd.DataFrame(rows, index=room_names, columns=columns)

    def plot_heatmap(self, building, day):
        """Draws the occupancy table as a heatmap. Red means the room is almost full,
        yellow means there are still many free seats and white means nobody is there."""
        table = self.occupancy(building, day)
        plt.figure(figsize=(9, 0.6 * len(table) + 1.5))
        plt.imshow(table, cmap="YlOrRd", vmin=0, vmax=100, aspect="auto")
        plt.colorbar(label="% of usable seats in use")
        plt.xticks(range(len(table.columns)), table.columns)
        plt.yticks(range(len(table.index)), table.index)
        for i in range(len(table.index)):
            for j in range(len(table.columns)):
                value = table.iloc[i, j]
                if not np.isnan(value):
                    color = "black"
                    if value > 60:
                        color = "white"
                    plt.text(j, i, str(int(value)) + "%", ha="center", va="center", color=color)
        plt.title("Occupancy of " + building + " on " + day)
        plt.show()

    def export_csv(self, file_name="room_plan.csv"):
        """Saves the room plan of all courses in a new CSV file."""
        self.results().to_csv(file_name, index=False)
        print("Room plan saved in", file_name)

    def load_holidays(self, country, start, end):
        """Gets the public holidays of a country from the Nager.Date API.
        I only keep the holidays of the whole country, not the regional ones.
        If there is no internet, the tool still works, just without holidays."""
        self.holidays = {}
        country = country.upper()
        first_year = pd.to_datetime(start).year
        last_year = pd.to_datetime(end).year
        try:
            for year in range(first_year, last_year + 1):
                url = "https://date.nager.at/api/v3/PublicHolidays/" + str(year) + "/" + country
                answer = requests.get(url, timeout=10)
                data = json.loads(answer.text)
                for holiday in data:
                    if holiday["global"]:
                        self.holidays[holiday["date"]] = holiday["name"]
            print("Holidays loaded for", country + ":", len(self.holidays))
        except Exception:
            self.holidays = {}
            print("I could not load the holidays for", country + ".")
            print("Maybe there is no internet or the country code is wrong.")

    def holiday_warnings(self, start, end):
        """Goes through every day of the semester and counts the classes of each course.
        If a class falls on a holiday, the course loses it and I write a warning."""
        warnings = []
        days = pd.date_range(start, end)
        for course in self.courses:
            classes = 0
            lost = []
            for day in days:
                if day.day_name()[:3] == course.day:
                    classes = classes + 1
                    date_text = str(day.date())
                    if date_text in self.holidays:
                        short_date = date_text[8:10] + "." + date_text[5:7]
                        lost.append(self.holidays[date_text] + " " + short_date)
            if len(lost) > 0:
                warnings.append(course.name + " loses " + str(len(lost)) + " of " + str(classes) +
                                " classes: " + ", ".join(lost))
        return warnings
