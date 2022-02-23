INDIRECTION = 0
RID_COLUMN = 1
SCHEMA_ENCODING_COLUMN = 3

from lstore.page import *
from lstore.config import *
from lstore.record import *
from lstore.index import Index
import math

phyPGread        = lambda s, p, b, x, r: (s.page_ranges[p].base_pages[b].columns_list[x].read(r))
phyPGread4tailPG = lambda s, p, t, x, r: (s.page_ranges[p].tail_pages[t].columns_list[x].read(r))
phyPGwrite        = lambda d, s, p, b, x, r: (s.page_ranges[p].base_pages[b].columns_list[x].write(d, r))
phyPGwrite4tailPG = lambda d, s, p, t, x, r: (s.page_ranges[p].tail_pages[t].columns_list[x].write(d, r))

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
    def __init__(self, num_columns: int, parent_key: int, pr_key: int):
        self.table_key = parent_key  # not used for milestone 1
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

    def __init__(self, name, num_columns, key, db_pool):
        self.name = name
        self.key = key
        self.num_columns = num_columns
        self.db_pool = db_pool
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

        if math.floor(self.num_base_records / ENTRIES_PER_PAGE_RANGE) > len(self.page_ranges) - 1:
            self.page_ranges.append(PageRange(self.num_columns, self.key, len(self.page_ranges)))

        self.page_directory[rid] = {
            'page_range': math.floor(self.num_base_records / ENTRIES_PER_PAGE_RANGE),
            'base_page': math.floor(self.num_base_records % ENTRIES_PER_PAGE_RANGE / ENTRIES_PER_PAGE),
            'page_index': self.num_base_records % ENTRIES_PER_PAGE,
            'deleted': False,
            'is_base_record': True
        }
        self.num_base_records += 1
        return rid

    def save_page_range(self, page_obj, file_desp):
        # Write all the base pages
        for b_pg in range(BASE_PAGE_COUNT):
            for col in range(self.num_columns + META_COLUMN_COUNT):
                file_desp.write(page_obj.base_pages[b_pg].columns_list[col].data)
                # Remove Data
                page_obj.base_pages[b_pg].columns_list[col].data = None
        # Write all the tail pages
        for t_pg in range(len(page_obj.tail_pages)):
            for col in range(self.num_columns + META_COLUMN_COUNT):
                file_desp.write(page_obj.tail_pages[t_pg].columns_list[col].data)
                # Remove Data
                page_obj.tail_pages[t_pg].columns_list[col].data = None
        file_desp.close()
        return

    def load_page_range(self, page_obj, file_desp):
        # Number of tail pages = (Total size / page size) - base pages
        # Read all the base pages back
        for b_pg in range(BASE_PAGE_COUNT):
            for col in range(self.num_columns + META_COLUMN_COUNT):
                page_obj.base_pages[b_pg].columns_list[col].data = bytearray(file_desp.read(PAGE_SIZE))
        # Read all the tail pages back
        for t_pg in range(len(page_obj.tail_pages)):
            for col in range(self.num_columns + META_COLUMN_COUNT):
                page_obj.tail_pages[t_pg].columns_list[col].data = bytearray(file_desp.read(PAGE_SIZE))
        return page_obj
    
    """
    # Load a page if it is not already in the bufferpool and
    # drop the LRU (Least Recently Used) page by replacing the space with None
    # - If page is already in the pool, move it to the front of the ordered dict
    #   to indicate that it is the MRU (most recently used)
    """
    def load_if_not_in_pool(self, record_info):
        # Check if page range is in the bufferpool
        page_loc = (self.name, record_info.get('page_range'))
        if page_loc in self.db_pool:
            # If it is in the pool, move to the end (signify MRU)
            self.db_pool.move_to_end(page_loc)
        else:
            # If the pool doesn't have any more space
            if len(self.db_pool) >= MAX_POOL_SIZE:
                # Pop the least recently used item
                lru, _ = self.db_pool.popitem(last=False)
                # Save it to persistent data
                s_tn, s_pr = lru
                save_file = open(f"{s_tn}-{s_pr}.pr", "wb+")
                # dump(self.page_ranges[s_pr], save_file)
                self.save_page_range(self.page_ranges[s_pr], save_file)
                # Try to load page range if page existed
                try:
                    l_tn, l_pr = page_loc
                    load_file = open(f"{l_tn}-{l_pr}.pr", "rb")
                    # page_obj = load(load_file)
                    # self.page_ranges[l_pr] = page_obj
                    self.page_ranges[l_pr] = self.load_page_range(self.page_ranges[l_pr], load_file)
                except FileNotFoundError:
                    # It's a new page, already in the pool, don't do anything
                    pass
                # Add to the bufferpool
                self.db_pool[page_loc] = time()
            else:
                # If the pool still has some space, just add to it
                self.db_pool[page_loc] = time()
        
        return True

    def write_new_record(self, record: Record, rid: int) -> bool:
        record_info = self.page_directory.get(rid)
        if record_info is not None:
            # Load the page to write if not already in the bufferpool
            self.load_if_not_in_pool(record_info)
            for i in range(len(record.all_columns)):
                phyPGwrite(record.all_columns[i], self, record_info.get('page_range'), \
                    record_info.get('base_page'), i, record_info.get('page_index'))

            return True
        else:
            return False

    def update_record(self, updated_record: Record, rid: int) -> bool:
        rid_info = self.page_directory.get(rid)

        # Load the page to update if not already in the bufferpool
        self.load_if_not_in_pool(rid_info)
        pr = rid_info.get('page_range')

        relative_rid = self.page_ranges[pr].num_tail_records
        tail_pg = math.floor(relative_rid / ENTRIES_PER_PAGE)
        if tail_pg > len(self.page_ranges[pr].tail_pages) - 1:
            self.page_ranges[pr].create_new_tail_page()

        self.page_ranges[pr].num_tail_records += 1

        new_update_rid = self.num_records
        self.num_records += 1
        pg_idx = relative_rid % ENTRIES_PER_PAGE
        self.page_directory[new_update_rid] = {
            'page_range': pr,
            'tail_page': tail_pg,
            'page_index': pg_idx,
            'is_base_record': False
        }

        base_pg = rid_info.get('base_page')  # get original INDIR data
        pp_index = rid_info.get('page_index')
        updated_record.all_columns[INDIRECTION] = phyPGread(self, pr, base_pg, INDIRECTION, pp_index)

        updated_record.all_columns[RID_COLUMN] = new_update_rid

        for i in range(len(updated_record.all_columns)):
            phyPGwrite4tailPG(updated_record.all_columns[i], self, pr, tail_pg, i, pg_idx)

        t1 = phyPGwrite(new_update_rid, self, pr, base_pg, INDIRECTION, pp_index)
        t2 = phyPGwrite(updated_record.all_columns[SCHEMA_ENCODING_COLUMN], self, pr, base_pg, SCHEMA_ENCODING_COLUMN, pp_index)
        return t1 and t2

    def read_record(self, rid) -> Record:
        record_info = self.page_directory.get(rid)
        # Load the page to read if not already in the bufferpool
        self.load_if_not_in_pool(record_info)
        all_entries = []
        pr = record_info.get("page_range")
        basePG = record_info.get("base_page")
        pp_index = record_info.get("page_index")

        for col in range(self.num_columns + META_COLUMN_COUNT):
            all_entries.append(phyPGread(self, pr, basePG, col, pp_index))

        user_cols = all_entries[KEY_COLUMN:]
        schema_encode = all_entries[SCHEMA_ENCODING_COLUMN]

        if schema_encode:
            column_update_indices = []
            for i in range(KEY_COLUMN, self.num_columns + META_COLUMN_COUNT):
                if schema_encode & (1 << i - META_COLUMN_COUNT) > 0:
                    column_update_indices.append(i)
            ind_dict = self.page_directory.get(phyPGread(self, pr, basePG, INDIRECTION, pp_index))

            for index in column_update_indices:
                user_cols[index - META_COLUMN_COUNT] = phyPGread4tailPG(self, pr, ind_dict.get('tail_page'), index, ind_dict.get('page_index'))

        return Record(all_entries[KEY_COLUMN], rid, schema_encode, user_cols)
