from lstore.index import Index
from struct import pack, unpack
from lstore.page import Page


METADATA_CT = 4
INDIRECTION_COLUMN = 0
RID_COLUMN = 1
TIMESTAMP_COLUMN = 2
SCHEMA_ENCODING_COLUMN = 3
NONE = -1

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
        self.all_page_range = []
        self.all_page_range.append(self.new_page_range())

    def __merge(self):
        print("merge is happening")
        pass

    def new_page_range(self):
        page_range_obj = PageRange(self.num_columns, len(self.all_page_range))
        return page_range_obj

    def get_current_page_range(self) -> int:
        # Find the index of page range with room
        for i in range(len(self.all_page_range)):
            if self.all_page_range[i].has_capacity():
                return i
        # If all the page ranges are full, then create a new one and return a new index
        self.all_page_range.append(self.new_page_range())
        return len(self.all_page_range) -  1

class BasePage:
    """
    :param num_columns: int     # number of columns per base page
    :param page_range_key: int  # the key of the page range
    :param base_page_key: int   # the key of the base page
    """
    def __init__(self, num_columns: int, page_range_key: int, base_page_key: int) -> None:
        self.physical_pages = []
        for col in range(num_columns + METADATA_CT):
            self.physical_pages.append(Page(id=col))
        self.page_range_key = page_range_key
        self.key = base_page_key
        self.__cur_index = 0
    
    def has_capacity(self) -> bool:
        return self.physical_pages[0].has_capacity()

    def get_current_index(self) -> int:
        return self.__cur_index

    def increment_current_index(self) -> None:
        self.__cur_index += 1
        return
    
    def insert_record(self, indirection, rid, timestamp, schema_end, data):
        # Insert metadata
        self.physical_pages[INDIRECTION_COLUMN].write(indirection)
        self.physical_pages[RID_COLUMN].write(rid)
        self.physical_pages[TIMESTAMP_COLUMN].write(timestamp)
        self.physical_pages[SCHEMA_ENCODING_COLUMN].write(schema_end)
        
        # Insert data values
        for data_col in range(len(data)):
            self.physical_pages[data_col + METADATA_CT].write(pack("!i", data[data_col]))
        
        # Increment number of records
        self.increment_current_index()
    
    def retrieve_records(self, data_offset):
        return [unpack("!i", pp.data[data_offset * 4: data_offset * 4 + 4])[0] for pp in self.physical_pages]
    
    def merge_data(self, data_offset: int, new_data: list):
        for pp in range(4, len(self.physical_pages)):
            if new_data[pp] != -1:
                self.physical_pages[pp].data[data_offset * 4: data_offset * 4 + 4] = pack("!i", new_data[pp])
        return
    
    def delete_data(self, data_offset):
        # Replace all the bytes with null value (0)
        for pp in self.physical_pages:
            pp.data[data_offset * 4: data_offset * 4 + 4] = pack("!i", 0)
        return

class TailPage:
    """
    :param num_columns: int     # number of columns per tail page
    :param base_page_key: int   the key of the base page
    """
    def __init__(self, num_columns: int, page_range_key: int, tail_page_key: int) -> None:
        self.physical_pages = []
        self.page_range_key = page_range_key
        self.key = tail_page_key
        self.__cur_index = 0
        for col in range(num_columns + METADATA_CT):
            self.physical_pages.append(Page(id=col))
    
    def has_capacity(self) -> bool:
        return self.physical_pages[0].has_capacity()
    
    def get_current_index(self) -> int:
        return self.__cur_index

    def increment_current_index(self) -> None:
        self.__cur_index += 1
        return
    
    def insert_record(self, indirection, rid, timestamp, schema_end, data):
        # Insert metadata
        self.physical_pages[INDIRECTION_COLUMN].write(indirection)
        self.physical_pages[RID_COLUMN].write(rid)
        self.physical_pages[TIMESTAMP_COLUMN].write(timestamp)
        self.physical_pages[SCHEMA_ENCODING_COLUMN].write(schema_end)
        
        # Insert data values
        for data_col in range(len(data)):
            if data[data_col] is None:
                pack_val = pack("!i", NONE)
            else:
                pack_val = pack("!i", data[data_col])
            self.physical_pages[data_col + METADATA_CT].write(pack_val)
        
        # Increment number of records
        self.increment_current_index()

    def retrieve_records(self, data_offset):
        return [unpack("!i", pp.data[data_offset * 4: data_offset * 4 + 4])[0] for pp in self.physical_pages]

class PageRange:
    """
    :param num_columns: int    # Specify number of columns per page
    :param page_range_key: int  # Key of the page range in a table
    :param physical_page_ct: int  # Number of physical base pages per page range. (Default to 4 base pages)
    """

    def __init__(self, num_columns: int, page_range_key: int, physical_page_ct=4) -> None:
        self.num_columns = num_columns
        self.page_range_key = page_range_key

        # create the base and tail of the page range here below
        self.base_page = []
        self.tail_page = []

        for i in range(physical_page_ct):
            self.base_page.append(BasePage(num_columns, page_range_key, i))
        self.tail_page.append(TailPage(num_columns, page_range_key, 0))

    def make_new_tail_page(self) -> int:
        """
        creates new tail page within page range instance,
        :param self:
        :return: integer value, which is the index of the new tail page for the tail page list
        of base page
        """
        tail_page_index = len(self.tail_page)
        new_tail_page = TailPage(self.num_columns, tail_page_index)
        self.tail_page.append(new_tail_page)
        return tail_page_index
    
    def has_capacity(self) -> bool:
        return not all([bp.has_capacity() for bp in self.base_page])

    def insert_to_base(self, indirection, rid, timestamp, schema_end, data):
        base_page_ind = -1
        for i in range(len(self.base_page)):
            if self.base_page[i].has_capacity():
                base_page_ind = i
        cur_offset = self.base_page[i].get_current_index()
        self.base_page[base_page_ind].insert_record(indirection, rid, timestamp, schema_end, data)
        return base_page_ind, cur_offset

    def retrieve_record(self, page_offset, data_offset, query_cols):
        data = self.base_page[page_offset].retrieve_records(data_offset)
        queried_cols = []
        for col in range(len(query_cols)):
            if query_cols[col] == 1:
                queried_cols.append(data[4 + col])
        return Record(data[RID_COLUMN], data[4], queried_cols)
    
    def update_record(self, indirection, rid, timestamp, schema_end, data):
        tail_page_ind = -1
        for i in range(len(self.tail_page)):
            if self.tail_page[i].has_capacity():
                tail_page_ind = i
        cur_offset = self.tail_page[i].get_current_index()
        self.tail_page[tail_page_ind].insert_record(indirection, rid, timestamp, schema_end, data)
        return tail_page_ind, cur_offset
    
    def merge_tail_with_base(self, base_location, tail_location):
        base_page_offset, base_data_offset = base_location
        tail_page_offset, tail_data_offset = tail_location
        tail_record = self.tail_page[tail_page_offset].retrieve_records(tail_data_offset)
        self.base_page[base_page_offset].merge_data(base_data_offset, tail_record)
        return

    def delete_record(self, base_page, data_offset):
        self.base_page[base_page].delete_data(data_offset)
        return
