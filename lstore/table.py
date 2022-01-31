from lstore.index import Index
from time import time
from lstore.page import Page
import uuid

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
        self.base_page = []
        self.base_page.append(self.create_logical_page(num_columns, "base"))
        self.tail_page = []
        self.tail_page.append(self.create_logical_page(num_columns, "tail"))

    def __merge(self):
        print("merge is happening")
        pass

    def create_logical_page(self, num_cols: int, page_type: str) -> list:
        if page_type == "base":
            logical_page_id = f"base-{len(self.base_page)}"
            return [Page(logical_page_id) for _ in range(num_cols)]
        if page_type == "tail":
            logical_page_id = f"base-{len(self.tail_page)}"
            return [Page(logical_page_id) for _ in range(num_cols)]
        raise ValueError("Invalid Argument: Should be either 'base' or 'tail'")
