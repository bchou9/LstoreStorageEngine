from lstore.index import Index
from time import time

INDIRECTION_COLUMN = 0
RID_COLUMN = 1
TIMESTAMP_COLUMN = 2
SCHEMA_ENCODING_COLUMN = 3


class Record:

    def __init__(self, rid, key, columns):
        self.rid = rid
        self.key = key
        self.columns = columns

class Table:

    """
    :param name: string         #Table name
    :param num_columns: int     #Number of Columns: all columns are integer
    :param key: int             #Index of table key in columns
    """
    def __init__(self, name, num_columns, key):
        self.name = name
        self.key = key
        self.num_columns = num_columns
        # TODO: Assign rid to current page record. Ex: Page ID + offset
        self.page_directory = {}
        self.index = Index(self)
        # TODO: Store physical pages in the table. 1 physical page per 1 column.
        self.logical_page = []
        pass

    def __merge(self):
        print("merge is happening")
        pass
 
