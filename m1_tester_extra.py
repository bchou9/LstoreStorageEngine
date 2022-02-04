from asyncio.windows_events import NULL
from distutils.log import error
from lstore.db import Database
from lstore.query import Query

db = Database()
grades_table = db.create_table('Grades', 5, 0)
query = Query(grades_table)

numtests = 0
numerrors = 0
errors = []

testname =  "Insert duplicate key"
numtests += 1
query.insert(906659671, 0, 0, 0, 0)
if query.insert(906659671, 1, 1, 1, 1):
    numerrors += 1
    errors.append(testname)


testname =  "Insert NULL value into column"
numtests += 1
if query.insert(906659672, NULL, 0, 0, 0):
    numerrors += 1
    errors.append(testname)


testname = "Update nonexistent key"
numtests += 1
if query.update(906659673, [1, 1, 1, 1, 1]):
    numerrors += 1
    errors.append(testname)


print("Passed " + str(numtests-numerrors) + " of " + str(numtests) + " test cases.")
print("Tests failed:")
for e in errors:
    print(e)