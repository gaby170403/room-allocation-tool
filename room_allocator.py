"""
My final project for Py4Sci: a small tool that gives every course of the timetable a free room.

There are three classes. A Room is one room of the university, a Course is one course of the
timetable and the RoomAllocator does the actual work. The notebook app.ipynb only uses these classes
to show the results.
"""
import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests
import seaborn as sns


class Room(object):
    """One room of the university. In bookings I save when the room is taken:
    the key is (day, hour), for example ("Mon", 8), and the value is the name of the course."""

    def __init__(self, name, building, capacity, room_type):
        self.name = name
        self.building = building
        self.capacity = capacity
        self.room_type = room_type
        self.bookings = {}

    def usable_seats(self, free_seats):
        """How many seats I can really use. free_seats is how many seats stay empty between two
        students: with 0 every seat counts, with 1 only every second seat (exam week) and with 2
        every third seat. I use // because half a seat makes no sense."""
        return self.capacity // (free_seats + 1)

    def fits(self, course, free_seats):
        """True if the room has the right type and enough usable seats for the course. It doesn't
        check the time, that's what is_free does."""
        if self.room_type != course.room_type:
            return False
        if self.usable_seats(free_seats) < course.students:
            return False
        return True

    def is_free(self, course):
        """True if the room is free in every hour of the course. If even one hour is already booked,
        I can't use the room."""
        for hour in course.hours():
            if (course.day, hour) in self.bookings:
                return False
        return True

    def book(self, course):
        """Books the room for every hour of the course. I only save the course name, that is enough
        to find the students later."""
        for hour in course.hours():
            self.bookings[(course.day, hour)] = course.name

    def clear_bookings(self):
        """Deletes all the bookings. I need this because the allocation runs again every time a
        slider moves."""
        self.bookings = {}

    def show(self):
        """Prints the room in one line, so I can check it fast."""
        print(self.name, "|", self.building, "|", self.capacity, "seats |", self.room_type)


class Course(object):
    """One course of the timetable. The day, the start time and the duration are already fixed by
    the faculty, my tool only looks for a room. room and status change later in assign_rooms."""

    def __init__(self, name, faculty, students, room_type, day, start, duration):
        self.name = name
        self.faculty = faculty
        self.students = students
        self.room_type = room_type
        self.day = day
        self.start = start
        self.duration = duration
        self.room = "-"
        self.status = "unassigned"

    def hours(self):
        """Turns the start time and the duration into a list of hours,
        for example "08:00" and 2 hours give [8, 9].
        Courses always start at a full hour, so I only need the part before the ":"."""
        first_hour = int(self.start.split(":")[0])
        hours = []
        for hour in range(first_hour, first_hour + self.duration):
            hours.append(hour)
        return hours

    def show(self):
        """Prints the course in one line, so I can check it fast."""
        print(self.name, "|", self.faculty, "|", self.students, "students |",
              self.day, self.start, "|", self.duration, "h |", self.room_type)


def weekday(date):
    """Returns the weekday of a date like "2027-03-15" as short text, for example "Mon". I use
    Zeller's formula, so I don't need any date library, only integer division and modulo. The
    formula counts January and February as month 13 and 14 of the year before, and h = 0 means
    Saturday, that's why the list starts with "Sat"."""
    year = int(date[0:4])
    month = int(date[5:7])
    day = int(date[8:10])
    if month < 3:
        month = month + 12
        year = year - 1
    k = year % 100
    j = year // 100
    h = (day + 13 * (month + 1) // 5 + k + k // 4 + j // 4 + 5 * j) % 7
    names = ["Sat", "Sun", "Mon", "Tue", "Wed", "Thu", "Fri"]
    return names[h]


class RoomAllocator(object):
    """The main class. It keeps the lists of rooms and courses and the holidays, and it does the
    room allocation."""

    def __init__(self, rooms_file, courses_file):
        self.rooms = []
        self.courses = []
        self.holidays = {}
        self.free_seats = 0
        self.courses_file = courses_file
        self.day_names = {"Mon": "Monday", "Tue": "Tuesday", "Wed": "Wednesday",
                          "Thu": "Thursday", "Fri": "Friday"}
        self.seat_rules = {0: "normal week", 1: "exam week, 1 free seat between students",
                           2: "strict exams, 2 free seats between students"}
        self.load_rooms(rooms_file)
        self.load_courses(courses_file)

    def load_rooms(self, rooms_file):
        """Reads the rooms CSV with pandas and makes one Room for every row. I use int() for the
        capacity because pandas gives back its own number type."""
        table = pd.read_csv(rooms_file, delimiter=",")
        for i in range(len(table)):
            row = table.iloc[i]
            room = Room(row["room"], row["building"], int(row["capacity"]), row["room_type"])
            self.rooms.append(room)

    def load_courses(self, courses_file):
        """Same as load_rooms, but for the courses: one Course for every row of the file."""
        table = pd.read_csv(courses_file, delimiter=",")
        for i in range(len(table)):
            row = table.iloc[i]
            course = Course(row["course"], row["faculty"], int(row["students"]), row["room_type"],
                            row["day"], row["start"], int(row["duration"]))
            self.courses.append(course)

    def find_room(self, course, building, free_seats):
        """Looks for the smallest free room in one building that fits the course. I take the
        smallest one on purpose, so the big rooms stay free for big courses. It returns a list: with
        one room inside, or empty if nothing fits, so I only have to check len(found)."""
        found = []
        for room in self.rooms:
            if room.building == building and room.fits(course, free_seats) and room.is_free(course):
                if len(found) == 0 or room.capacity < found[0].capacity:
                    found = [room]
        return found

    def biggest_first(self):
        """Returns the courses sorted from the most students to the fewest. It works like selection
        sort: every round I look for the biggest course that is not in order yet and add it at the
        end. most starts at 0, that's fine because every course has at least one student. It's not
        the fastest way to sort, but for about 240 courses it takes only a few milliseconds."""
        order = []
        while len(order) < len(self.courses):
            most = 0
            for course in self.courses:
                if (course in order) == False and course.students > most:
                    most = course.students
                    biggest = course
            order.append(biggest)
        return order

    def assign_rooms(self, free_seats=0):
        """The main part of the tool. It's a greedy approach: the biggest courses go first, because
        they are the hardest to place. Every course first tries a room in its own building, then in
        Central, and if nothing is free it stays unassigned. It doesn't always find the perfect
        plan, but it's simple and fast. free_seats is 0 if nothing is given, a normal week."""
        self.free_seats = free_seats
        for room in self.rooms:
            room.clear_bookings()

        for course in self.biggest_first():
            course.room = "-"
            course.status = "unassigned"

            found = self.find_room(course, course.faculty, free_seats)
            if len(found) > 0:
                course.status = "own building"
            else:
                found = self.find_room(course, "Central", free_seats)
                if len(found) > 0:
                    course.status = "to Central"

            if len(found) > 0:
                found[0].book(course)
                course.room = found[0].name

    def results(self):
        """Builds the table with the results. I read courses.csv again and add four columns:
        building, room, usable seats and status. This only works because the rows are in the same
        order as self.courses (both come from the same file), so courses.csv shouldn't change while
        the app is open."""
        table = pd.read_csv(self.courses_file, delimiter=",")
        building_of = {}
        seats_of = {}
        for room in self.rooms:
            building_of[room.name] = room.building
            seats_of[room.name] = room.usable_seats(self.free_seats)
        buildings = []
        rooms = []
        seats = []
        statuses = []
        for course in self.courses:
            if course.room == "-":
                buildings.append("-")
                rooms.append("-")
                seats.append("-")
            else:
                buildings.append(building_of[course.room])
                rooms.append(course.room)
                seats.append(seats_of[course.room])
            statuses.append(course.status)
        table["building"] = buildings
        table["room"] = rooms
        table["usable_seats"] = seats
        table["status"] = statuses
        return table

    def schedule(self, building, day):
        """Returns the rows of one day for one building: the courses of that faculty and the
        courses that got a room in that building. For Central these are the courses that were moved
        there."""
        table = self.results()
        keep = []
        for i in range(len(table)):
            row = table.iloc[i]
            if row["day"] == day and (row["faculty"] == building or row["building"] == building):
                keep.append(i)
        return table.iloc[keep]

    def summary(self, table):
        """Counts how many courses of the table are in their own building, in Central or without a
        room, and puts it in one short line for the heatmap title and the printout."""
        own = len(table[table["status"] == "own building"])
        central = len(table[table["status"] == "to Central"])
        unassigned = len(table[table["status"] == "unassigned"])
        return (str(len(table)) + " courses: " + str(own) + " in their own building, " +
                str(central) + " moved to Central, " + str(unassigned) + " without a room")

    def occupancy(self, building, day):
        """Prepares the data for the heatmap, like a timetable: one row for every hour from 8 to 17
        and one column for every room of the building. For each box I save the number of students
        and the percent of usable seats that is taken. Empty boxes get np.nan, so seaborn leaves
        them white. It returns four things: room names, hour names, students and percents."""
        students_of = {}
        for course in self.courses:
            students_of[course.name] = course.students
        rooms = []
        room_names = []
        for room in self.rooms:
            if room.building == building:
                rooms.append(room)
                room_names.append(room.name + "\n" + str(room.usable_seats(self.free_seats)) + " seats")
        hour_names = []
        students = []
        rows = []
        for hour in range(8, 18):
            hour_names.append(str(hour))
            student_row = []
            row = []
            for room in rooms:
                number = 0
                percent = np.nan
                if (day, hour) in room.bookings:
                    number = students_of[room.bookings[(day, hour)]]
                    percent = 100 * number / room.usable_seats(self.free_seats)
                student_row.append(number)
                row.append(percent)
            students.append(student_row)
            rows.append(row)
        return room_names, hour_names, np.array(students), np.array(rows)

    def plot_heatmap(self, building, day):
        """Draws the timetable of one building and one day as a seaborn heatmap. The color is how
        full the room is (yellow = lots of free seats, dark red = full) and the number in a box is
        how many students are there. On dark boxes I write the number in white, otherwise you can't
        read it. The title also shows the summary of that day."""
        room_names, hour_names, students, percents = self.occupancy(building, day)
        table = self.schedule(building, day)
        fig, ax = plt.subplots(figsize=(8, 5.2))
        sns.heatmap(percents, vmin=0, vmax=100, linewidths=.5, cmap="YlOrRd")
        for i in range(len(hour_names)):
            for j in range(len(room_names)):
                if students[i, j] > 0:
                    text = str(students[i, j])
                    color = "black"
                    if percents[i, j] > 60:
                        color = "white"
                    ax.text(j + 0.5 - 0.06 * len(text), i + 0.65, text, color=color)
        ax.xaxis.set(ticks=np.arange(len(room_names)) + 0.5, ticklabels=room_names)
        ax.yaxis.set(ticks=np.arange(len(hour_names)) + 0.5, ticklabels=hour_names)
        plt.title(building + " on " + self.day_names[day] + ": " + self.seat_rules[self.free_seats] + "\n" +
                  self.summary(table) + "\n" +
                  "Number in a box = students in the room, color = how full the room is (in %)",
                  fontsize=13)
        plt.xlabel("Room")
        plt.ylabel("Hour (8 = from 8:00 to 9:00)")
        plt.show()

    def export_csv(self, file_name="room_plan.csv"):
        """Writes the room plan of all courses into a CSV file, one line per course. I write it by
        hand with open and write. That's fine here because none of the values has a comma inside."""
        table = self.results()
        columns = ["course", "faculty", "students", "room_type", "day", "start", "duration",
                   "building", "room", "usable_seats", "status"]
        f = open(file_name, "w")
        f.write(",".join(columns) + "\n")
        for i in range(len(table)):
            row = table.iloc[i]
            values = []
            for column in columns:
                values.append(str(row[column]))
            f.write(",".join(values) + "\n")
        f.close()
        print("The room plan of all courses was saved in", file_name)

    def load_holidays(self, country, region, start, end):
        """Gets the public holidays from the Nager.Date API, for every year of the semester (a
        winter semester has two). I keep the holidays of the whole country ("global") and the
        holidays of one region, for example "DE-BY" for Bavaria, where my university is. If the
        request fails, for example without internet, holidays stays empty and the rest of the tool
        still works."""
        self.holidays = {}
        country = country.upper()
        first_year = int(start[0:4])
        last_year = int(end[0:4])
        try:
            for year in range(first_year, last_year + 1):
                url = "https://date.nager.at/api/v3/PublicHolidays/" + str(year) + "/" + country
                answer = requests.get(url)
                data = json.loads(answer.text)
                for holiday in data:
                    if holiday["global"] or region in holiday["counties"]:
                        self.holidays[holiday["date"]] = holiday["name"]
            print("Public holidays loaded for", region + ":", len(self.holidays))
        except:
            self.holidays = {}
            print("I could not load the holidays for", country + ".")
            print("Maybe there is no internet or the country code is wrong.")

    def holidays_on(self, day, start, end):
        """Returns the holidays inside the semester that fall on one weekday, for example all the
        Mondays. On these dates all the courses of that day are cancelled. The dates are strings
        like "2027-04-05", and because the year comes first I can compare them like normal text."""
        found = []
        for date in self.holidays.keys():
            if date >= start and date <= end and weekday(date) == day:
                short_date = date[8:10] + "." + date[5:7]
                found.append(self.holidays[date] + " " + short_date)
        return found
