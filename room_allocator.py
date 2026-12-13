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
import seaborn as sns


class Room(object):
    """One room of the university. It knows its seats and when it is already booked."""

    def __init__(self, name, building, capacity, room_type):
        self.name = name
        self.building = building
        self.capacity = capacity
        self.room_type = room_type
        self.bookings = {}

    def usable_seats(self, free_seats):
        """Returns how many seats I can really use.
        free_seats is how many seats stay free between two students. With 0 every seat counts,
        with 1 only every second seat (exam week) and with 2 only every third seat."""
        return self.capacity // (free_seats + 1)

    def fits(self, course, free_seats):
        """Checks if the room is good for the course.
        The room type has to be the same and there have to be enough seats."""
        if self.room_type != course.room_type:
            return False
        if self.usable_seats(free_seats) < course.students:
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
        self.room = "-"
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


def weekday(date):
    """Gives back the day of the week of a date like "2027-03-15", for example "Mon".
    I use Zeller's formula, it only needs the day, the month and the year.
    In this formula January and February count as month 13 and 14 of the year before."""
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
    """Reads the rooms and the courses and gives every course the best free room."""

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

    def find_room(self, course, building, free_seats):
        """Looks only in one building for the smallest free room that fits.
        It gives back a list with the best room inside, or an empty list if no room is good."""
        found = []
        for room in self.rooms:
            if room.building == building and room.fits(course, free_seats) and room.is_free(course):
                if len(found) == 0 or room.capacity < found[0].capacity:
                    found = [room]
        return found

    def biggest_first(self):
        """Gives back the courses in a new list, from the biggest to the smallest.
        Every round I look for the biggest course that is not in the new list yet.
        Every course has at least one student, so most can start at 0."""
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
        """Gives every course a room. I start with the biggest courses,
        so they still find a big room."""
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
        """Reads the courses file again and adds four new columns to the table:
        the building, the room, the usable seats of that room and the status of every course.
        The rows have the same order as self.courses, because both come from the same file."""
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
        """Gives back only the courses of one day that belong to this building:
        its own courses and the courses that got a room there."""
        table = self.results()
        keep = []
        for i in range(len(table)):
            row = table.iloc[i]
            if row["day"] == day and (row["faculty"] == building or row["building"] == building):
                keep.append(i)
        return table.iloc[keep]

    def summary(self, table):
        """Counts the courses of a results table and writes one short line about them."""
        own = len(table[table["status"] == "own building"])
        central = len(table[table["status"] == "to Central"])
        unassigned = len(table[table["status"] == "unassigned"])
        return (str(len(table)) + " courses: " + str(own) + " in their own building, " +
                str(central) + " moved to Central, " + str(unassigned) + " without a room")

    def occupancy(self, building, day):
        """Looks at the rooms of one building and the hours of one day, like a timetable:
        one row for every hour and one column for every room.
        For every hour and room it saves how many students are there and
        how many percent of the usable seats are taken, for the color.
        It gives back the room names, the hours, the students and a numpy array with the percents."""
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
        """Draws the timetable of one building and one day as a heatmap with seaborn,
        like in the pandas notebook. The number in a box is how many students are in the room.
        The color shows how full the room is: yellow means many free seats, red means full
        and white means nobody is there. The title also says how many courses got a room."""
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
                  "Number in a box = students in the room, color = how full the room is", fontsize=13)
        plt.xlabel("Room")
        plt.ylabel("Hour (8 = from 8:00 to 9:00)")
        plt.show()

    def export_csv(self, file_name="room_plan.csv"):
        """Saves the room plan of all courses in a new CSV file, one line for every course."""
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

    def load_holidays(self, country, start, end):
        """Gets the public holidays of a country from the Nager.Date API.
        I only keep the holidays of the whole country, not the regional ones.
        If there is no internet, the tool still works, just without holidays."""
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
                    if holiday["global"]:
                        self.holidays[holiday["date"]] = holiday["name"]
            print("Public holidays loaded for", country + ":", len(self.holidays))
        except:
            self.holidays = {}
            print("I could not load the holidays for", country + ".")
            print("Maybe there is no internet or the country code is wrong.")

    def holidays_on(self, day, start, end):
        """Gives back the holidays inside the semester that fall on this day of the week,
        for example all the holidays on a Monday. On these dates the classes of that day don't happen.
        The dates are text like "2027-04-05", so I can compare them like words."""
        found = []
        for date in self.holidays.keys():
            if date >= start and date <= end and weekday(date) == day:
                short_date = date[8:10] + "." + date[5:7]
                found.append(self.holidays[date] + " " + short_date)
        return found
