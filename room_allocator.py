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
        self.ratio = 1.0
        self.courses_file = courses_file
        self.day_names = {"Mon": "Monday", "Tue": "Tuesday", "Wed": "Wednesday",
                          "Thu": "Thursday", "Fri": "Friday"}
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
                if best_room == None or room.capacity < best_room.capacity:
                    best_room = room
        return best_room

    def biggest_first(self):
        """Gives back the courses in a new list, from the biggest to the smallest.
        Every round I look for the biggest course that is not in the new list yet."""
        order = []
        while len(order) < len(self.courses):
            biggest = None
            for course in self.courses:
                if course not in order:
                    if biggest == None or course.students > biggest.students:
                        biggest = course
            order.append(biggest)
        return order

    def assign_rooms(self, ratio=1.0):
        """Gives every course a room. I start with the biggest courses,
        so they still find a big room."""
        self.ratio = ratio
        for room in self.rooms:
            room.clear_bookings()

        for course in self.biggest_first():
            course.room = None
            course.status = "unassigned"

            room = self.find_room(course, course.faculty, ratio)
            if room != None:
                course.status = "own building"
            else:
                room = self.find_room(course, "Central", ratio)
                if room != None:
                    course.status = "to Central"

            if room != None:
                room.book(course)
                course.room = room.name

    def results(self):
        """Reads the courses file again and adds four new columns to the table:
        the building, the room, the usable seats of that room and the status of every course.
        The rows have the same order as self.courses, because both come from the same file."""
        table = pd.read_csv(self.courses_file, delimiter=",")
        building_of = {}
        seats_of = {}
        for room in self.rooms:
            building_of[room.name] = room.building
            seats_of[room.name] = room.usable_seats(self.ratio)
        buildings = []
        rooms = []
        seats = []
        statuses = []
        for course in self.courses:
            if course.room == None:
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
        return (str(len(table)) + " courses, " + str(own) + " in their own building, " +
                str(central) + " moved to Central, " + str(unassigned) + " without a room")

    def occupancy(self, building, day):
        """Looks at the rooms of one building and the hours of one day.
        For every room and hour it calculates how many percent of the usable seats are taken.
        It gives back the room names, the hours and a numpy array with the percents."""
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
        hour_names = []
        for hour in hours:
            hour_names.append(str(hour) + ":00")
        return room_names, hour_names, np.array(rows)

    def plot_heatmap(self, building, day):
        """Draws the occupancy as a heatmap with seaborn, like in the pandas notebook.
        The number in a box is how many percent of the usable seats are taken.
        Red means the room is almost full, yellow means there are still many free seats
        and white means nobody is there."""
        room_names, hour_names, percents = self.occupancy(building, day)
        plt.figure(figsize=(8, 0.5 * len(room_names) + 2))
        ax = sns.heatmap(percents, vmin=0, vmax=100, annot=True, fmt=".0f", linewidths=.5,
                         cmap="YlOrRd")
        ax.xaxis.set(ticks=np.arange(len(hour_names)) + 0.5, ticklabels=hour_names)
        ax.yaxis.set(ticks=np.arange(len(room_names)) + 0.5, ticklabels=room_names)
        plt.title(building + " on " + self.day_names[day] + "\n" +
                  "Number in each box = % of the usable seats taken\n" +
                  "(usable seats = " + str(int(self.ratio * 100)) + " % of all seats)", fontsize=13)
        plt.xlabel("Hour")
        plt.ylabel("Room")
        plt.show()

    def export_csv(self, file_name="room_plan.csv"):
        """Saves the room plan of all courses in a new CSV file, one line for every course."""
        table = self.results()
        f = open(file_name, "w")
        f.write("course,faculty,students,room_type,day,start,duration,building,room,usable_seats,status\n")
        for i in range(len(table)):
            values = []
            for value in table.iloc[i]:
                values.append(str(value))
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
        for date in self.holidays:
            if date >= start and date <= end and weekday(date) == day:
                short_date = date[8:10] + "." + date[5:7]
                found.append(self.holidays[date] + " " + short_date)
        return found
