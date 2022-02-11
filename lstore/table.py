INDIRECTION = 0
RID_COLUMN = 1
SCHEMA_ENCODING_COLUMN = 3

from lstore.page import *
from lstore.config import *
from lstore.record import *
from lstore.index import Index
import math

class BasePage:
    def __init__(self, num_columns: int, parent_key: int, bp_key: int):
        self.columns_list = []
        for i in range(num_columns + META_COLUMN_COUNT):
            self.columns_list.append(Page(i))
        self.pr_key = parent_key
        self.key = bp_key

class TailPage:
    def __init__(self, num_columns: int, key: int):
        self.key = key
        self.columns_list = []
        for i in range(num_columns + META_COLUMN_COUNT):
            self.columns_list.append(Page(i))

class PageRange:
    def __init__(self, num_columns: int, parent_key: int, pr_key:int):
        self.table_key = parent_key #not used for milestone 1
        self.num_columns = num_columns
        self.key = pr_key
        self.num_tail_records = 0
        self.base_pages = []
        self.tail_pages = []

        for i in range(BASE_PAGE_COUNT):
            self.base_pages.append(BasePage(num_columns, pr_key, i))
        self.tail_pages.append(TailPage(num_columns, 0))

    def create_new_tail_page(self):
        self.tail_pages.append(TailPage(self.num_columns, len(self.tail_pages)))

class Table:
    """
    :param name: string             table name
    :param num_columns: int         Num of data col
    :param page_directory: dict     Map of 'RID' to  record
    :param book: list               List of Page_range objs
    :param num_records: int         no of records in table
    :param num_columns: dict        dict of names associated with cols according the col's key
    :param key: int                 Int key associated with  table
    """
    def __init__(self, name, num_columns, key):
        self.name = name
        self.key = key
        self.num_columns = num_columns
        self.num_records = 0
        self.num_base_records = 0
        self.index = Index(self)
        self.page_directory = {}
        self.page_ranges = []
        self.page_ranges.append(PageRange(num_columns, key, 0))

    def __merge(self):
        pass

    def new_base_rid(self) -> int:
        rid = self.num_records
        self.num_records += 1
        relative_rid = self.num_base_records

        if math.floor(self.num_base_records / ENTRIES_PER_PAGE_RANGE) > len(self.page_ranges) - 1:
            self.create_new_page_range()

        base_page_index = math.floor(self.num_base_records % ENTRIES_PER_PAGE_RANGE / ENTRIES_PER_PAGE)
        physical_page_index = self.num_base_records % ENTRIES_PER_PAGE_RANGE % ENTRIES_PER_PAGE
        self.page_directory[rid] = {
            'page_range': math.floor(self.num_base_records / ENTRIES_PER_PAGE_RANGE),
            'base_page': base_page_index,
            'page_index': physical_page_index,
            'deleted': False,
            'is_base_record': True
        }
        self.num_base_records += 1
        return rid

    def create_new_page_range(self) -> int:
        new_page_range = PageRange(self.num_columns, self.key, len(self.page_ranges))
        self.page_ranges.append(new_page_range)
        return new_page_range.key

    def write_new_record(self, record: Record, rid: int) -> bool:
        record_info = self.page_directory.get(rid)
        for i in range(len(record.all_columns)):
            self \
                .page_ranges[record_info.get('page_range')] \
                .base_pages[record_info.get('base_page')] \
                .columns_list[i] \
                .write(record.all_columns[i], record_info.get('page_index'))

        return True

    def update_record(self, updated_record: Record, rid: int) -> bool:
        rid_info = self.page_directory.get(rid)
        pr = rid_info.get('page_range')

        relative_rid = self.page_ranges[pr].num_tail_records

        if math.floor(relative_rid / ENTRIES_PER_PAGE) > len(self.page_ranges[pr].tail_pages) - 1:
            self.page_ranges[pr].create_new_tail_page()

        self.page_ranges[pr].num_tail_records += 1

        new_update_rid = self.num_records
        self.num_records += 1
        self.page_directory[new_update_rid] = {
            'page_range': pr,
            'tail_page': math.floor(relative_rid / ENTRIES_PER_PAGE),
            'page_index': relative_rid % ENTRIES_PER_PAGE,
            'is_base_record': False
        }

        bp = rid_info.get('base_page')
        pp_index = rid_info.get('page_index')
        updated_record.all_columns[INDIRECTION] = self\
            .page_ranges[pr]\
            .base_pages[bp]\
            .columns_list[INDIRECTION]\
            .read(pp_index)
        updated_record.all_columns[RID_COLUMN] = new_update_rid

        new_rid_dict = self.page_directory.get(new_update_rid)

        for i in range(len(updated_record.all_columns)):
            self.page_ranges[new_rid_dict.get('page_range')]\
                .tail_pages[new_rid_dict.get('tail_page')]\
                .columns_list[i]\
                .write(updated_record.all_columns[i], new_rid_dict.get('page_index'))

        return self\
                   .page_ranges[pr]\
                   .base_pages[bp]\
                   .columns_list[INDIRECTION]\
                   .write(new_update_rid, pp_index)\
               and self\
                   .page_ranges[pr]\
                   .base_pages[bp]\
                   .columns_list[SCHEMA_ENCODING_COLUMN]\
                   .write(updated_record.all_columns[SCHEMA_ENCODING_COLUMN], pp_index)

    def read_record(self, rid) -> Record:
        record_info = self.page_directory.get(rid)
        all_entries = []
        pg = record_info.get("page_range")
        bs = record_info.get("base_page")
        pp_index = record_info.get("page_index")

        for col in range(self.num_columns + META_COLUMN_COUNT):
            all_entries.append(self.page_ranges[pg].base_pages[bs].columns_list[col].read(pp_index))

        user_cols = all_entries[KEY_COLUMN: ]
        schema_encode = all_entries[SCHEMA_ENCODING_COLUMN]

        if not schema_encode:
            return Record(all_entries[KEY_COLUMN], rid, schema_encode, user_cols)
        else:
            column_update_indices = []
            for i in range(KEY_COLUMN, self.num_columns + META_COLUMN_COUNT):
                if schema_encode & (1 << i - META_COLUMN_COUNT) > 0:
                    column_update_indices.append(i)
            ind_dict = self.page_directory.get(self\
                                               .page_ranges[pg]\
                                               .base_pages[bs]\
                                               .columns_list[INDIRECTION]\
                                               .read(pp_index))
            for index in column_update_indices:
                user_cols[index - META_COLUMN_COUNT] = self\
                    .page_ranges[pg]\
                    .tail_pages[ind_dict.get('tail_page')]\
                    .columns_list[index]\
                    .read(ind_dict.get('page_index'))

        return Record(all_entries[KEY_COLUMN], rid, schema_encode, user_cols)

    def record_does_exist(self, key):
        for page_range in self.page_ranges:
            for base_page in page_range.base_pages:
                for i in range(ENTRIES_PER_PAGE):
                    if base_page.columns_list[KEY_COLUMN].read(i) == key:
                        found_rid = base_page.columns_list[RID_COLUMN].read(i)
                        if not self.page_directory[found_rid]["deleted"]:
                            return found_rid
                        else:
                            return None