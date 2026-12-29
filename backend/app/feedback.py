"""The rules of teacher feedback. To change a rule, change it here."""

# Answered from 1 (poor) to 5 (excellent). Each key is a column of FeedbackResponse.
QUESTIONS = {
    "clarity": "Explains the subject clearly",
    "preparation": "Comes prepared and on time",
    "pace": "Covers the syllabus at a good speed",
    "support": "Answers questions and helps with doubts",
    "fairness": "Marks fairly and returns work on time",
}

# With fewer answers than this a teacher could guess who said what,
# so no ratings or comments are shown at all.
MIN_RESPONSES = 5
