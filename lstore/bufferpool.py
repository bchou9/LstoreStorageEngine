import threading
from datetime import datetime

from lstore.page import *

class Frame:
    def __init__(self, path_to_page_on_disk, table_name):
        self.all_columns = []
        self.access_ct = 0 # no of times the page was accessed
        self.time_in_bufferpool = 0 # last time the page was accessed
        self.path_to_page_on_disk = path_to_page_on_disk
        self.table_name = table_name
        self.dirty_bit = False
        self.pin = threading.Lock() # pin is managed by threading library to prevent conflicts
        self.tuple_key = None

class Bufferpool:
    def __init__(self, path_to_root):
        self.frames = []
        self.frame_dir = {}  #(table_name, page_range, base_or_tail_page_index, is_base_rec)
        self.frame_count = 0
        self.path_to_root = path_to_root
        self.merge_buffer = False

    def is_record_in_pool(self, table_name, pg_dir_rid) -> bool:
        is_base_rec = pg_dir_rid.get("is_base_rec")
        pg_range = pg_dir_rid.get("page_range")

        if is_base_rec:
            return (table_name, pg_range, pg_dir_rid.get("base_page"), is_base_rec) in self.frame_dir
        else:
            return (table_name, pg_range, pg_dir_rid.get("tail_page"), is_base_rec) in self.frame_dir

    def get_page_frame(self, table_name, pg_dir_rid) -> int:
        is_base_rec = pg_dir_rid.get("is_base_rec")
        pg_range = pg_dir_rid.get("page_range")

        if is_base_rec:
            return self.frame_dir.get((table_name, pg_range, pg_dir_rid.get("base_page"), is_base_rec))
        else:
            return self.frame_dir.get((table_name, pg_range, pg_dir_rid.get("tail_page"), is_base_rec))

    def load_page(self, table_name: str, num_columns: int, pg_range_ind: int, pg_ind: int, is_base_rec: bool):
        if not is_base_rec:
            path_to_page = f"{self.path_to_root}/{table_name}/page_range_{pg_range_ind}/" \
                           f"tail_pages/tail_page_{pg_ind}.bin"
        else:
            path_to_page = f"{self.path_to_root}/{table_name}/page_range_{pg_range_ind}/" \
                           f"base_page_{pg_ind}.bin"

        if self.frame_count == BUFFERPOOL_FRAME_CT and not self.merge_buffer:
            # Evict a frame if the bufferpool is full and is not being used to merge tail pages
            index = 0
            frame_index = 0
            last_page = self.frames[0]
            min_time = last_page.time_in_bufferpool

            for frame in self.frames:
                if frame.time_in_bufferpool < min_time:
                    min_time = frame.time_in_bufferpool
                    last_page = frame
                    frame_index = index
                elif frame.time_in_bufferpool == min_time:
                    if frame.access_ct < last_page.access_ct:
                        # frame has less access count
                        min_time = frame.time_in_bufferpool
                        last_page = frame
                        frame_index = index
                index += 1

            # evict oldest, least accessed page and write it back to disk
            if last_page.dirty_bit:
                write_to_disk(last_page.path_to_page_on_disk, last_page.all_columns)
                self.frames[frame_index].dirty_bit = False

            del self.frame_dir[last_page.tuple_key]
            self.frames[frame_index] = Frame(path_to_page, table_name)
        else:
            frame_index = self.frame_count
            self.frames.append(Frame(path_to_page, table_name))

        self.frames[frame_index].time_in_bufferpool = datetime.now()
        self.frames[frame_index].all_columns = [Page(i) for i in range(num_columns + META_COLUMN_COUNT)]

        # performing the actual loading of the columns of the page frame from disk
        self.load_page_frame(frame_index)

        frame_info = (table_name, pg_range_ind, pg_ind, is_base_rec)
        self.frame_dir[frame_info] = frame_index
        self.frames[frame_index].tuple_key = frame_info

        if self.frame_count < BUFFERPOOL_FRAME_CT or self.merge_buffer:
            self.frame_count += 1
        return frame_index

    def load_page_from_rid(self, name, pg_dir_rid, num_columns):
        pg_range = pg_dir_rid.get('page_range')
        is_base_rec = pg_dir_rid.get('is_base_rec')

        if is_base_rec:
            page = pg_dir_rid.get('base_page')
        else:
            page = pg_dir_rid.get('tail_page')

        self.load_page(name, num_columns, pg_range, page, is_base_rec)

    def load_page_frame(self, frame_index):
        read_from_disk(self.frames[frame_index].path_to_page_on_disk, self.frames[frame_index].all_columns)

    def commit_page(self, frame_index):
        if not self.frames[frame_index].dirty_bit:
            return False
        else:
            write_to_disk(self.frames[frame_index].path_to_page_on_disk, self.frames[frame_index].all_columns)
            self.frames[frame_index].dirty_bit = False

    def commit_all_frames(self):
        for i in range(len(self.frames)):
            if self.frames[i].dirty_bit:
                self.commit_page(frame_index=i)

    def get_frame(self, name, pg_dir_rid):
        page_frame_index = self.get_page_frame(name, pg_dir_rid)
        return self.frames[page_frame_index]

    def get_indirection_frame(self, name, pg_range, pg_dir_indirect):
        is_base_rec = pg_dir_indirect.get("is_base_rec")

        if is_base_rec:
            ind_frame_index = self.frame_dir.get((name, pg_range, pg_dir_indirect.get("base_page"), is_base_rec))
        else:
            ind_frame_index = self.frame_dir.get((name, pg_range, pg_dir_indirect.get("tail_page"), is_base_rec))

        return self.frames[ind_frame_index]

    def reload_page_from_frame(self, name, page_from_rid):
        page_frame_instance = self.get_page_frame(name, page_from_rid)
        self.load_page_frame(page_frame_instance)