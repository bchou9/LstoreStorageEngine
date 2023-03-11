from lstore.index import Index
from lstore.bufferpool import *
from lstore.config import *
from lstore.record import *
from lstore.page import *
import threading
import pickle
import math
import os

class PageRange:
    def __init__(self, num_columns: int, parent_key: int, pr_key: int):
        self.num_columns = num_columns
        self.table_key = parent_key
        self.key = pr_key
        self.num_tail_pages = 0
        self.num_tail_records = 0

class Table:
    def __init__(self, name: str, num_columns: int, key: int, path: str = None, bufferpool: Bufferpool = None,
                 is_new=True):
        self.name = name
        self.num_columns = num_columns
        self.key = key
        self.table_path = path
        self.num_base_records = 0
        self.num_tail_records = 0
        self.num_records = 0
        self.index = Index(self)
        self.page_ranges = []
        self.page_range_data = {}
        self.page_ranges.append(PageRange(num_columns, key, 0))
        self.num_page_ranges = 0
        self.bufferpool = bufferpool
        self.page_directory = {}
        self.lock_map = {}
        if is_new == True:
            self._allocate_page_range_to_disk()
        self.merge_lock = threading.Lock()
        self.column_names = {
            0: 'Indirection',
            1: 'RID',
            2: 'Base_RID',
            3: 'Timestamp',
            4: 'Schema'
        }

    def _allocate_page_range_to_disk(self):
        if os.path.isdir(f"{self.table_path}/page_range_{self.num_page_ranges}"):
            return False
        else:
            os.mkdir(f"{self.table_path}/page_range_{self.num_page_ranges}")
            for i in range(BASE_PAGE_COUNT):
                base_page_file = open(f"{self.table_path}/page_range_{self.num_page_ranges}/base_page_{i}.bin", "wb")
                for j in range(self.num_columns+META_COLUMN_COUNT):
                    base_page_file.write(bytearray(PAGE_SIZE))
                base_page_file.close()
            os.mkdir(f"{self.table_path}/page_range_{self.num_page_ranges}/tail_pages")

            self.page_range_data[self.num_page_ranges] = {
                "tail_page_count": 0,
                "num_tail_records": 0,
                "num_updates": 0,
                "path_to_tail_pages": f"{self.table_path}/page_range_{self.num_page_ranges}/tail_pages"
            }
            self._allocate_new_tail_page(self.num_page_ranges, \
                                         self.page_range_data[self.num_page_ranges].get("tail_page_count"))
            self.num_page_ranges += 1

    def _allocate_new_tail_page(self, page_range_index: int, tail_page_index: int):
        new_tail = open(f"{self.table_path}/page_range_{page_range_index}/tail_pages/tail_page_{tail_page_index}.bin", "wb")

        for i in range(self.num_columns + META_COLUMN_COUNT):
            new_tail.write(bytearray(PAGE_SIZE))
        new_tail.close()
        self.page_ranges[page_range_index].num_tail_pages += 1
        self.page_range_data[page_range_index]["tail_page_count"] += 1
        return True

    def merge(self, rid: int):
        rid_inst = self.page_directory.get(rid)
        if self.page_range_data[rid_inst.get('page_range')].get('num_updates') % MERGE_COUNT_TRIGGER == 0:
            merge_thread = threading.Thread(target=self.__merge)
            merge_thread.daemon = True
            merge_thread.start()
            return True
        else:
            return False

    def __merge(self):
        self.merge_lock.acquire()
        for i in range(len(self.bufferpool.frames)):
            tail_page_frame = self.bufferpool.frames[i]

            if tail_page_frame.dirty_bit:
                write_to_disk(tail_page_frame.path_to_page_on_disk, tail_page_frame.all_columns)
                tail_page_frame.dirty_bit = False

        print("ZZ merge")
        for pr_index in range(self.num_page_ranges):
            merge_buffer = Bufferpool(self.bufferpool.path_to_root)
            merge_buffer.merge_buffer = True
            # Check if all the resources are available to merge
            try: 
                # load base page into buffer
                for bp_index in range(BASE_PAGE_COUNT):
                    merge_buffer.load_page(self.name, self.num_columns, pr_index, bp_index, True)
                # load tail page into buffer
                for tp_index in range(self.page_ranges[pr_index].num_tail_pages):
                    merge_buffer.load_page(self.name, self.num_columns, pr_index, tp_index, False)
            except:
                # Process is still working, wait for next round when all the resources are available
                del merge_buffer
                self.merge_lock.release()
                return

            # traverse tail pages in reverse order, use base rid to update base page record and add to log
            # then use the base rid to update the BasePage record and
            # keep a log of which BasePages were updated

            updated_records = {}
            updated_base_pages = {}
            # for frame in range(merge_buffer.frame_count - 1, BASE_PAGE_COUNT - 1, -1):
            tp_start_frame_index = BASE_PAGE_COUNT
            tp_end_frame_index = merge_buffer.frame_count - 1

            for tail_page_frame in range(tp_end_frame_index, tp_start_frame_index - 1, -1):
                for tail_record_index in range(ENTRIES_PER_PAGE -1, -1, -1):
                    base_rid = merge_buffer.frames[tail_page_frame].all_columns[BASE_RID_COLUMN].read(tail_record_index)
                    if base_rid not in updated_records:
                        # latest update found
                        tail_rid = merge_buffer.frames[tail_page_frame].all_columns[RID_COLUMN].read(tail_record_index)

                        self.__base_page_update(merge_buffer=merge_buffer, base_rid=base_rid, tail_record_index=tail_record_index,
                                                tail_page_frame=tail_page_frame, tail_rid=tail_rid)

                        updated_records[base_rid] = True
                        base_page_info = self.page_directory.get(base_rid)
                        base_page = base_page_info.get('base_page')
                        updated_base_pages[base_page] = True

            # commit updated base page to disk
            for bp_frame in updated_base_pages:
                merge_buffer.frames[bp_frame].pin.acquire()
                merge_buffer.frames[bp_frame].dirty_bit = True
                merge_buffer.commit_page(bp_frame)
                merge_buffer.frames[bp_frame].pin.release()

            # load back update base page from disk to update bufferpool
            for base_page in updated_base_pages:
                page_dir_index = base_page * ENTRIES_PER_PAGE

                # Check if all the resources are available to merge
                record_info_instance = self.page_directory.get(page_dir_index)
                try:
                    if self.bufferpool.is_record_in_pool(self.name, record_info_instance):
                        self.bufferpool.reload_page(self.bufferpool.get_page_frame(self.name, record_info_instance))
                except:
                    # Process is still working, wait for next round when all the resources are available
                    del merge_buffer
                    self.merge_lock.release()
                    return
            del merge_buffer
        self.merge_lock.release()

    def __base_page_update(self, merge_buffer: Bufferpool, base_rid: int, tail_record_index: int, tail_page_frame: int, tail_rid: int):
        # performs the BasePage update for the merge process
        column_update_indices = []
        base_record_info = self.page_directory.get(base_rid)
        base_page_index = base_record_info.get('base_page')
        page_index = base_record_info.get('page_index')
        schema_encoding = merge_buffer.frames[base_page_index].all_columns[SCHEMA_ENCODING_COLUMN].read(page_index)

        for i in range(KEY_COLUMN, self.num_columns + META_COLUMN_COUNT):
            if schema_encoding & (1 << i - META_COLUMN_COUNT) > 0:
                column_update_indices.append(i)

        for col_index in column_update_indices:
            merge_buffer.frames[base_page_index].all_columns[col_index].write(merge_buffer.frames[tail_page_frame].all_columns[col_index].read(tail_record_index), page_index)

        self.page_directory[base_rid]['tps'] = tail_rid

    def populate_data_members(self, table_data):
        self.name = table_data["name"]
        self.column_names = table_data["column_names"]
        self.num_page_ranges = table_data["num_page_ranges"]
        self.key = table_data["key"]
        self.num_base_records = table_data["num_base_records"]
        self.num_tail_records = table_data["num_tail_records"]
        self.page_range_data = table_data["page_range_data"]
        self.num_columns = table_data["num_columns"]
        self.num_records = table_data["num_records"]
        self.table_path = table_data["table_path"]

    def close_table_page_directory(self):
        self.page_directory["table_data"] = {
            "name": self.name,
            "column_names": self.column_names,
            "num_page_ranges": self.num_page_ranges,
            "key": self.key,
            "num_base_records": self.num_base_records,
            "num_tail_records": self.num_tail_records,
            "page_range_data": self.page_range_data,
            "num_columns": self.num_columns,
            "num_records": self.num_records,
            "table_path": self.table_path,
        }

        page_directory_file = open(f"{self.table_path}/page_directory.pkl", "wb")
        if page_directory_file == False or page_directory_file == None:
            return False
        pickle.dump(self.page_directory, page_directory_file)
        page_directory_file.close()

        return True

    def new_base_rid(self) -> int:
        rid = self.num_records
        self.num_base_records += 1
        self.num_records += 1

        if self.num_base_records / ENTRIES_PER_PAGE_RANGE > self.num_page_ranges - 1:
            self.page_ranges.append(PageRange(self.num_columns, self.key, len(self.page_ranges)))
            self._allocate_page_range_to_disk()
        self.page_directory[rid] = {
            'page_range': math.floor(self.num_base_records / ENTRIES_PER_PAGE_RANGE),
            'base_page': math.floor(self.num_base_records % ENTRIES_PER_PAGE_RANGE / ENTRIES_PER_PAGE),
            'page_index': self.num_base_records % ENTRIES_PER_PAGE_RANGE % ENTRIES_PER_PAGE,
            'tps': 0,
            'deleted': False,
            'is_base_record': True
        }
        return rid

    def write_new_record(self, record: Record, rid: int) -> bool:
        self.merge_lock.acquire()
        if not self.bufferpool.is_record_in_pool(self.name, (self.page_directory.get(rid))):
            self.bufferpool.load_page(self.name, \
                                      self.num_columns, \
                                      (self.page_directory.get(rid)).get('page_range'), \
                                      (self.page_directory.get(rid)).get('base_page'), \
                                      (self.page_directory.get(rid)).get('is_base_record'))

        self.bufferpool.frames[self.bufferpool.frame_directory[(self.name, \
                                                                (self.page_directory.get(rid)).get('page_range'), \
                                                                (self.page_directory.get(rid)).get('base_page'), \
                                                                (self.page_directory.get(rid)).get('is_base_record'))]].pin.acquire()

        for i in range(len(record.all_columns)):
            self.bufferpool\
                .frames[self.bufferpool.frame_directory[(self.name, \
                                                         (self.page_directory.get(rid)).get('page_range'), \
                                                         (self.page_directory.get(rid)).get('base_page'), \
                                                         (self.page_directory.get(rid)).get('is_base_record'))]].all_columns[i].write(record.all_columns[i], \
                                                                                                                                      (self.page_directory.get(rid)).get('page_index'))

        self.bufferpool.frames[self.bufferpool.frame_directory[(self.name, \
                                                                (self.page_directory.get(rid)).get('page_range'), \
                                                                (self.page_directory.get(rid)).get('base_page'), \
                                                                (self.page_directory.get(rid)).get('is_base_record'))]].dirty_bit = True
        self.bufferpool.frames[self.bufferpool.frame_directory[(self.name, \
                                                                (self.page_directory.get(rid)).get('page_range'), \
                                                                (self.page_directory.get(rid)).get('base_page'), \
                                                                (self.page_directory.get(rid)).get('is_base_record'))]].access_count += 1
        self.bufferpool.frames[self.bufferpool.frame_directory[(self.name, \
                                                                (self.page_directory.get(rid)).get('page_range'), \
                                                                (self.page_directory.get(rid)).get('base_page'), \
                                                                (self.page_directory.get(rid)).get('is_base_record'))]].pin.release()
        self.merge_lock.release()
        return True

    def update_record(self, updated_record: Record, rid: int) -> bool:
        self.merge_lock.acquire()
        # begin working with Base
        if not self.bufferpool.is_record_in_pool(self.name, self.page_directory.get(rid)):
            self.bufferpool.load_page(self.name, \
                                      self.num_columns, \
                                      self.page_directory.get(rid).get('page_range'), \
                                      self.page_directory.get(rid).get('base_page'), \
                                      self.page_directory.get(rid).get("is_base_record"))

        self.bufferpool.frames[self.bufferpool.frame_directory[(self.name, \
                                                                self.page_directory.get(rid).get('page_range'), \
                                                                self.page_directory.get(rid).get('base_page'), \
                                                                self.page_directory.get(rid).get("is_base_record"))]].pin.acquire()
        # begin working with Base

        self.num_records += 1
        # if page range needs new tail page
        if math.floor(self.page_ranges[self.page_directory.get(rid).get('page_range')].num_tail_records / ENTRIES_PER_PAGE) > \
                self.page_range_data[self.page_directory.get(rid).get('page_range')]["tail_page_count"] - 1:
            self._allocate_new_tail_page(self.page_directory.get(rid).get('page_range'), \
                                         self.page_range_data[self.page_directory.get(rid).get('page_range')]["tail_page_count"])

        tail_page_index = math.floor(self.page_ranges[self.page_directory.get(rid).get('page_range')].num_tail_records / ENTRIES_PER_PAGE)
        self.page_ranges[self.page_directory.get(rid).get('page_range')].num_tail_records += 1
        self.page_range_data[self.page_directory.get(rid).get('page_range')]["num_tail_records"] += 1
        self.num_tail_records += 1

        self.page_directory[self.num_records] = {
            'page_range': self.page_directory.get(rid).get('page_range'),
            'tail_page': tail_page_index,
            'page_index': self.page_ranges[self.page_directory.get(rid).get('page_range')].num_tail_records % ENTRIES_PER_PAGE,
            'is_base_record': False
        }

        new_update_rid = self.num_records

        # begin working with Tail
        if not self.bufferpool.is_record_in_pool(self.name, self.page_directory.get(new_update_rid)):
            self.bufferpool.load_page(self.name, self.num_columns, self.page_directory.get(new_update_rid).get('page_range'), 
            self.page_directory.get(new_update_rid).get('tail_page'), False)

        try:
            # Page may accidentally got evicted from the previous load
            updated_record.all_columns[INDIRECTION] = self.bufferpool.frames[self.bufferpool.frame_directory[
            (self.name, self.page_directory.get(rid).get('page_range'), self.page_directory.get(rid).get('base_page'), 
            self.page_directory.get(rid).get("is_base_record"))]].all_columns[INDIRECTION].read(self.page_directory.get(rid).get('page_index'))
        except:
            # Reload the page if that's the case
            self.bufferpool.load_page(self.name, self.num_columns, self.page_directory.get(rid).get('page_range'),
                                      self.page_directory.get(rid).get('base_page'), self.page_directory.get(rid).get("is_base_record"))
            updated_record.all_columns[INDIRECTION] = self.bufferpool.frames[self.bufferpool.frame_directory[
            (self.name, self.page_directory.get(rid).get('page_range'), self.page_directory.get(rid).get('base_page'), 
            self.page_directory.get(rid).get("is_base_record"))]].all_columns[INDIRECTION].read(self.page_directory.get(rid).get('page_index'))

        updated_record.all_columns[RID_COLUMN] = new_update_rid

        try:
            # If page was previously evited then it will be unpinned, no need to release
            self.bufferpool.frames[self.bufferpool.frame_directory[(self.name, self.page_directory.get(rid).get('page_range'), \
                self.page_directory.get(rid).get('base_page'), self.page_directory.get(rid).get("is_base_record"))]].pin.release()
        except:
            # Do nothing if that's the case
            pass

        tail_page_frame_index = self.bufferpool.frame_directory.get((self.name, \
                                                                     self.page_directory.get(new_update_rid).get('page_range'), \
                                                                     self.page_directory.get(new_update_rid).get('tail_page'), False))
        
        self.bufferpool.frames[tail_page_frame_index].pin.acquire()
        for i in range(len(updated_record.all_columns)):
            self.bufferpool.frames[tail_page_frame_index].all_columns[i].write(updated_record.all_columns[i], self.page_directory.get(new_update_rid).get('page_index'))

        self.bufferpool.frames[tail_page_frame_index].dirty_bit = True
        self.bufferpool.frames[tail_page_frame_index].pin.release()

        base_page_frame_index = self.bufferpool.frame_directory[(self.name, self.page_directory.get(rid).get('page_range'), self.page_directory.get(rid).get('base_page'), self.page_directory.get(rid).get("is_base_record"))]
        
        self.bufferpool.frames[base_page_frame_index].pin.acquire()
        self.bufferpool.frames[base_page_frame_index].all_columns[INDIRECTION].write(new_update_rid, self.page_directory.get(rid).get('page_index'))
        self.bufferpool.frames[base_page_frame_index].all_columns[SCHEMA_ENCODING_COLUMN].write(updated_record.all_columns[SCHEMA_ENCODING_COLUMN], self.page_directory.get(rid).get('page_index'))

        # end with updating the Base
        self.bufferpool.frames[base_page_frame_index].dirty_bit = True
        self.bufferpool.frames[base_page_frame_index].pin.release()
        self.page_range_data[self.page_directory.get(rid).get('page_range')]['num_updates'] += 1
        self.merge_lock.release()
        return True

    def read_record(self, rid) -> Record:
        self.merge_lock.acquire()
        record_info = self.page_directory.get(rid)
        all_entries = []

        # begin with base page
        if not self.bufferpool.is_record_in_pool(self.name, record_info):
            self.bufferpool.load_page(self.name, \
                                      self.num_columns, \
                                      record_info.get("page_range"), \
                                      record_info.get("base_page"), \
                                      record_info.get("is_base_record"))

        frame_index = self.bufferpool.frame_directory.get((self.name, \
                                                           record_info.get("page_range"), \
                                                           record_info.get("base_page"), \
                                                           record_info.get("is_base_record")))

        # Pin Page while reading
        self.bufferpool.frames[frame_index].pin.acquire()

        for col in range(self.num_columns + META_COLUMN_COUNT):
            all_entries.append(self.bufferpool.frames[frame_index].all_columns[col].read(record_info.get("page_index")))

        # Unpin Page once done
        self.bufferpool.frames[frame_index].pin.release()

        user_cols = all_entries[KEY_COLUMN:]
        if not all_entries[SCHEMA_ENCODING_COLUMN]:
            self.merge_lock.release()
            return Record(all_entries[KEY_COLUMN], \
                          rid, \
                          rid, \
                          all_entries[SCHEMA_ENCODING_COLUMN], user_cols)

        ind_dict = self.page_directory.get(self.bufferpool.frames[frame_index]\
                                           .all_columns[INDIRECTION]\
                                           .read(record_info.get("page_index")))
        column_update_indices = []

        # begin with tail page
        if not self.bufferpool.is_record_in_pool(self.name, ind_dict):
            self.bufferpool.load_page(self.name, \
                                      self.num_columns, \
                                      record_info.get("page_range"), \
                                      ind_dict.get('tail_page'), \
                                      ind_dict.get("is_base_record"))
        
        # Pin page while accessing it
        self.bufferpool.frames[self.bufferpool.frame_directory.get((self.name, \
                  record_info.get("page_range"), \
                  ind_dict.get('tail_page'), \
                  ind_dict.get("is_base_record")))].pin.acquire()

        for i in range(KEY_COLUMN, self.num_columns + META_COLUMN_COUNT):
            if all_entries[SCHEMA_ENCODING_COLUMN] & (1 << i - META_COLUMN_COUNT) > 0:
                column_update_indices.append(i)

        for index in column_update_indices:
            user_cols[index - META_COLUMN_COUNT] = self.bufferpool.frames[self\
                .bufferpool\
                .frame_directory\
                .get((self.name, \
                      record_info.get("page_range"), \
                      ind_dict.get('tail_page'), \
                      ind_dict.get("is_base_record")))]\
                .all_columns[index]\
                .read(ind_dict.get('page_index'))

        # Unpin Page once done
        self.bufferpool.frames[self \
            .bufferpool \
            .frame_directory \
            .get((self.name, \
                  record_info.get("page_range"), \
                  ind_dict.get('tail_page'), \
                  ind_dict.get("is_base_record")))].pin.release()

        # done with tail Page
        self.merge_lock.release()
        return Record(all_entries[KEY_COLUMN],
                      self.bufferpool \
                      .frames[frame_index] \
                      .all_columns[INDIRECTION] \
                      .read(record_info.get("page_index")), rid, all_entries[SCHEMA_ENCODING_COLUMN], user_cols)