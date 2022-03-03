from lstore.config import * 
from lstore.page import *
from datetime import datetime
import threading

class Frame:
    def __init__(self, path_to_page_on_disk, table_name):
        self.all_columns = []
        self.time_in_bufferpool = 0 #last time the page was accessed
        self.access_count = 0
        self.path_to_page_on_disk = path_to_page_on_disk
        self.table_name = table_name
        self.dirty_bit = False
        self.pin = threading.Lock()
        self.tuple_key = None

class Bufferpool:
    def __init__(self, path_to_root):
        self.frames = []
        self.frame_directory = {}  #(table_name, page_range, base_or_tail_page_index, is_base_record)
        self.frame_count = 0
        self.path_to_root = path_to_root
        self.merge_buffer = False

    def is_record_in_pool(self, table_name, record_info: dict) -> bool:
        # print("Record is: ", (table_name, record_info.get("page_range"), record_info.get("base_page"), record_info.get("is_base_record")))
        if record_info.get("is_base_record"):
            return (table_name, record_info.get("page_range"), record_info.get("base_page"), record_info.get("is_base_record")) in self.frame_directory
            #     return False
            # return True
        else:
            return (table_name, record_info.get("page_range"), record_info.get("tail_page"), record_info.get("is_base_record")) in self.frame_directory
            #     return False
            # return True

    def get_page_frame(self, table_name, record_info: dict) -> int:
        if not record_info.get("is_base_record"):
            return self.frame_directory.get((table_name, \
                                             record_info.get("page_range"), \
                                             record_info.get("tail_page"), \
                                             record_info.get("is_base_record")))
        else:
            return self.frame_directory.get((table_name, \
                                             record_info.get("page_range"), \
                                             record_info.get("base_page"), \
                                             record_info.get("is_base_record")))

    def load_page(self, table_name: str, num_columns: int, page_range_index: int, base_page_index: int,
                  is_base_record: bool):
        if not is_base_record:
            path_to_page = f"{self.path_to_root}/{table_name}/page_range_{page_range_index}/" \
                           f"tail_pages/tail_page_{base_page_index}.bin"
        else:
            path_to_page = f"{self.path_to_root}/{table_name}/page_range_{page_range_index}/" \
                           f"base_page_{base_page_index}.bin"

        # print(path_to_page)
        if self.frame_count == BUFFERPOOL_FRAME_COUNT and not self.merge_buffer:
            # Evict a frame
            index = 0
            frame_index = 0
            last_page = self.frames[0]
            min_time = last_page.time_in_bufferpool

            for frame in self.frames:
                if frame.time_in_bufferpool < min_time:
                    min_time = frame.time_in_bufferpool
                    last_page = frame
                    frame_index = index
                if frame.time_in_bufferpool == min_time:
                    if frame.access_count >= last_page.access_count:
                        index += 1
                        continue
                    else:
                        # frame has less access count
                        min_time = frame.time_in_bufferpool
                        last_page = frame
                        frame_index = index
                index += 1

            if last_page.dirty_bit == True:
                write_to_disk(last_page.path_to_page_on_disk, last_page.all_columns)
                self.frames[frame_index].dirty_bit = False
            del self.frame_directory[last_page.tuple_key]
            self.frames[frame_index] = Frame(path_to_page, table_name)
        else:
            frame_index = self.frame_count
            self.frames.append(Frame(path_to_page, table_name))

        # self.frames[frame_index].pin = True
        self.frames[frame_index].time_in_bufferpool = datetime.now()
        self.frames[frame_index].all_columns = [Page(i) for i in range(num_columns + META_COLUMN_COUNT)]

        #for i in range(num_columns + META_COLUMN_COUNT):
        #    self.frames[frame_index].all_columns[i].read_from_disk(path_to_page, i)
        #read_from_disk(self.frames[frame_index].path_to_page_on_disk, self.frames[frame_index].all_columns)
        self.reload_page(frame_index)

        self.frame_directory[(table_name, page_range_index, base_page_index, is_base_record)] = frame_index
        self.frames[frame_index].tuple_key = (table_name, page_range_index, base_page_index, is_base_record)
        if self.frame_count < BUFFERPOOL_FRAME_COUNT or self.merge_buffer:
            self.frame_count += 1
        return frame_index

    def reload_page(self, frame_index: int):
        # for i in range(num_columns + META_COLUMN_COUNT):
        #     self.frames[frame_index].all_columns[i].read_from_disk(self.frames[frame_index].path_to_page_on_disk, i)
        read_from_disk(self.frames[frame_index].path_to_page_on_disk, self.frames[frame_index].all_columns)

    def commit_page(self, frame_index):
        if not self.frames[frame_index].dirty_bit:
            return False
        else:
            write_to_disk(self.frames[frame_index].path_to_page_on_disk, self.frames[frame_index].all_columns)
            self.frames[frame_index].dirty_bit = False
        
        # print(f"Should be this: {[d.data for d in self.frames[frame_index].all_columns]}")
        # to_print = open(self.frames[frame_index].path_to_page_on_disk, "rb")
        # print_data = to_print.read()
        # for i in range(ENTRIES_PER_PAGE * len(self.frames[frame_index].all_columns)):
        #     print(int.from_bytes(print_data[i * PAGE_RECORD_SIZE:(i * PAGE_RECORD_SIZE + PAGE_RECORD_SIZE)], "big"), end=" ")
        #     if i != 0 and i % ENTRIES_PER_PAGE == 0:
        #         print('')

    def commit_all_frames(self):
        for i in range(len(self.frames)):
            if self.frames[i].dirty_bit:
                self.commit_page(frame_index=i)