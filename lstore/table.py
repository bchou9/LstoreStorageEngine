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

class BasePage:
    """
    :param tail_page_list: list      a list of all tail pages of that base page
    :param columns_list: list        the data columns for the pages
    :param tail_page_count: int      number of tail pages we have
    :param key: int                  the key of the page range - based on the key of the base page
    :param page_range_key: int               the page range key that is from the table
    """
    def __init__(self, num_columns: int, parent_key: int, base_page_key: int):
        self.columns_list = []
        for i in range(num_columns + GLOBAL_COL_CT):
            self.columns_list.append(Page(id = i))
        self.page_range_key = parent_key
        self.key = base_page_key

class TailPage:
    """
    :param column_list: list    the columns of the tail page
    :param base_page_key: int   the key of the base page
    """
    def __int__(self, num_columns: int, base_page_key: int):
        self.key = base_page_key
        for i in range(num_columns + GLOBAL_COL_CT):
            self.columns_list.append(Page(id=i))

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

class PageRange:
    """
    :param pages: list         # list of all Base pages instances within the page range
    :param table_key: int      # the key value of the table which is mapped into the table
    :param key: int            # key of the page range which is in the table of the database system
    """

    def __init__(self, num_columns: int, table_key: int, page_range_key: int):
        self.num_columns = num_columns
        self.table_key = table_key
        self.page_range_key = page_range_key

        # create the base and tail of the page range here below
        self.base_page = []
        self.tail_page = []

        for i in range(BASE_PAGE_CT):
            self.base_page.append(BasePage(num_columns, page_range_key, i))
        self.tail_page.append(TailPage(num_columns, 0))

    def make_new_tail_page(self) -> int:
        """
        creates new tail page within page range instance,
        :param self:
        :return: integer value, which is the index of the new tail page for the tail page list
        of base page
        """
        tail_page_index = len(self.tail_page)
        temp_tail_page = TailPage(self.num_columns, tail_page_index)
        self.tail_page.append(temp_tail_page)
        return tail_page_index
