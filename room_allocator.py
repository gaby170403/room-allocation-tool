"""
Room allocation tool, my final project for Py4Sci.

Here I wrote the classes of my project. A Room is one room of the university
and a Course is one course of the timetable.
"""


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
