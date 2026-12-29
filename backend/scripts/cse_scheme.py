"""The subjects of B.Tech CSE at P. R. Pote Patil College, scheme 2023-27.

Semesters 3 to 7 name one elective for each elective slot. A few names and codes
follow the college's website, where they differ from the printed scheme.
"""

from sqlalchemy.orm import Session

from app.grading import Scheme
from app.models import Course, Subject

T100, T50 = Scheme.THEORY_100, Scheme.THEORY_50
LAB, CONTINUOUS = Scheme.PRACTICAL_50, Scheme.CONTINUOUS_50

# Semester -> (code, name, credits, marks scheme)
CSE_SUBJECTS = {
    1: [
        ("CS101", "Applied Mathematics I", 4, T100),
        ("CS102", "Applied Physics", 3, T100),
        ("CS103", "Computer Programming", 3, T100),
        ("CS104", "Problem Solving Techniques", 3, T100),
        ("CS105", "Introduction to Data Analysis", 1, T50),
        ("CS106", "Professional Communication Skill", 2, T50),
        ("CS107", "Applied Physics Lab", 1, LAB),
        ("CS108", "Computer Programming Lab", 1, LAB),
        ("CS109", "Introduction to Data Analysis Lab", 1, LAB),
        ("CS110", "Yoga", 2, LAB),
    ],
    2: [
        ("CS201", "Applied Mathematics II", 4, T100),
        ("CS202", "Applied Chemistry", 3, T100),
        ("CS203", "Object Oriented Programming for Problem Solving", 3, T100),
        ("CS204", "Digital Electronics", 3, T100),
        ("CS205", "Basics of Internet Technology", 2, T50),
        ("CS206", "Indian Knowledge System", 2, T50),
        ("CS207", "Applied Chemistry Lab", 1, LAB),
        ("CS208", "Object Oriented Programming for Problem Solving Lab", 1, LAB),
        ("CS209", "Web Development Lab", 2, LAB),
        ("CS210", "Sports", 2, LAB),
        ("MLC211", "Analytical Skills & Verbal Ability II", 0, T100),
    ],
    3: [
        ("CS301", "Computer Architecture and Organization", 3, T100),
        ("CS302", "Data Structure and Algorithm", 3, T100),
        ("CS304", "Quantitative Analysis and Logical Thinking (OE I)", 3, T100),
        ("CS305", "Engineering Economics", 2, T50),
        ("CS306", "Ethics in IT", 2, T50),
        ("CS307", "Data Structure and Algorithm Lab", 1, LAB),
        ("CS308", "Programming Skills Lab I (JS and React)", 1, LAB),
        ("CS309", "Hardware and Networking Lab", 1, LAB),
        ("CS310", "Community Engagement Project", 1, CONTINUOUS),
    ],
    4: [
        ("CS401", "Operating System", 3, T100),
        ("CS402", "Programming Methodology", 3, T100),
        ("CS403", "Computer Networks", 3, T100),
        ("CS405", "Quantitative and Logical Proficiency (OE II)", 2, T50),
        ("CS406", "Universal Human Values", 2, T50),
        ("CS407", "Operating System Lab", 1, LAB),
        ("CS408", "Programming Methodology Lab", 1, LAB),
        ("CS409", "Programming Skills (MongoDB and NodeJS) Lab", 1, LAB),
        ("CS410", "Computer Networks Lab", 1, LAB),
    ],
    5: [
        ("CS501", "Software Engineering", 3, T100),
        ("CS502", "Discrete Mathematics and Automata Theory", 3, T100),
        ("CS503", "Database Management System", 3, T100),
        ("CS504", "Cyber Security (PE I)", 3, T100),
        ("CS506", "Soft Skills Proficiency (OE III)", 2, T50),
        ("CS507", "Database Management System Lab", 1, LAB),
        ("CS508", "Programming Skills III (Python) Lab", 1, LAB),
        ("CS509", "Mobile Application Design Lab", 1, LAB),
        ("CS510", "Software Engineering Lab", 1, LAB),
    ],
    6: [
        ("CS601", "Algorithms", 3, T100),
        ("CS602", "Compiler Design", 3, T100),
        ("CS603", "Cloud Computing", 3, T100),
        ("CS604", "Network Security and Cryptography (PE II)", 3, T100),
        ("CS605", "Cyber Law and Security Policies (PE III)", 3, T100),
        ("CS607", "Algorithms Lab", 1, LAB),
        ("CS608", "Compiler Design Lab", 1, LAB),
        ("CS610", "Campus Recruitment Training", 0, CONTINUOUS),
        ("ML610", "Mini Project on MDM", 1, LAB),
    ],
    7: [
        ("CS701", "Artificial Intelligence", 3, T100),
        ("CS702", "Data Science", 3, T100),
        ("CS70301", "System Security (PE IV)", 3, T100),
        ("CS70402", "Blockchain Technology (PE V)", 3, T100),
        ("CS70503", "Agile and Scrum Methodology (PE VI)", 3, T100),
        ("CS706", "Artificial Intelligence Lab", 1, LAB),
        ("CS707", "Augmented Reality and Virtual Reality Lab", 1, LAB),
        ("CS708", "Digital Marketing Lab", 1, LAB),
        ("CS709", "Major Project", 4, Scheme.PROJECT_200),
    ],
    8: [
        ("CS801", "Entrepreneurship Development", 2, Scheme.THEORY_CONTINUOUS_50),
        ("CS802", "Research Methodology", 2, Scheme.THEORY_CONTINUOUS_50),
        ("CS803", "Technical Report Writing (MIL/English)", 2, Scheme.THEORY_CONTINUOUS_50),
        ("CS804", "Internship / On Job Training", 12, Scheme.INTERNSHIP_300),
    ],
}

# The minor slot of each semester: (credits, marks scheme). The scheme also names
# a semester 7 subject for each minor, but gives it no credits or marks.
MINOR_SLOTS = {3: (3, T100), 4: (3, T100), 5: (2, T50), 6: (2, T50)}

# The department that offers the minor -> (semester, code, name). A student takes one.
CSE_MINORS = {
    "Artificial Intelligence & Data Science": [
        (3, "AI303", "Introduction to Artificial Intelligence & Data Science"),
        (4, "AI403", "Mathematics for Data Science"),
        (5, "AI505", "Programming in Data Science"),
        (6, "AI606", "Machine Learning Techniques"),
    ],
    "Computer Science & Engineering (AIML)": [
        (3, "ML303", "Introduction to Artificial Intelligence (MDM I)"),
        (4, "ML404", "Machine Learning (MDM II)"),
        (5, "ML505", "Deep Learning (MDM III)"),
        (6, "ML606", "Generative AI (MDM IV)"),
    ],
    "Civil Engineering": [
        (3, "CE303", "Construction Materials"),
        (4, "CE403", "Building Planning & Estimation"),
        (5, "CE505", "Construction Techniques & Equipment"),
        (6, "CE606", "Smart City & Sustainable Development"),
    ],
    "Electronics & Telecommunication Engineering": [
        (3, "ET303", "Introduction to IoT"),
        (4, "ET403", "IoT: Architecture & Communication Protocol"),
        (5, "ET505", "Programming with IoT Boards"),
        (6, "ET606", "IoT Security"),
    ],
    "Electrical Engineering": [
        (3, "EE303", "Fundamentals of Electric Vehicles"),
        (4, "EE403", "Electric Drives for Electric Vehicles"),
        (5, "EE505", "Battery Management Systems"),
        (6, "EE606", "Condition Monitoring and Predictive Maintenance"),
    ],
    "Mechanical Engineering": [
        (3, "ME303", "Introduction to Mechanical Systems"),
        (4, "ME403", "Robotics"),
        (5, "ME505", "Industrial Automation"),
        (6, "ME606", "Computer Integrated Manufacturing"),
    ],
}


def add_cse_subjects(db: Session, course: Course) -> int:
    """Add the subjects that the course does not have yet. Returns how many.

    A subject that is already there keeps its name, credits and marks scheme, and
    only gets its minor.
    """
    rows = [
        (number, code, name, credits, scheme, None)
        for number, subjects in CSE_SUBJECTS.items()
        for code, name, credits, scheme in subjects
    ] + [
        (number, code, name, *MINOR_SLOTS[number], minor)
        for minor, subjects in CSE_MINORS.items()
        for number, code, name in subjects
    ]
    semesters = {semester.number: semester for semester in course.semesters}
    existing = {(s.number, subject.code): subject for s in semesters.values() for subject in s.subjects}
    added = 0
    for number, code, name, credits, scheme, minor in rows:
        subject = existing.get((number, code))
        if subject:
            subject.minor = minor
            continue
        db.add(
            Subject(
                semester=semesters[number], code=code, name=name, credits=credits,
                scheme=scheme, minor=minor,
            )
        )
        added += 1
    return added
