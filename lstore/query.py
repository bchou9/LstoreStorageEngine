from lstore.table import *
from lstore.index import *
from lstore.record import *
from lstore.config import *
from copy import deepcopy
from math import ceil
import threading

class Query:
    def __init__(self, table):
        self.table = table
        self.shared_lock = threading.Lock() 
        self.exclusive_lock = threading.Lock() 

    def delete(self, key):
        rid = self.table.index.locate(0, key)[0]
        selected_record = self.table.read_record(rid)
        self.table.index.delete(selected_record.columns)
        if rid is not None:
            self.table.page_directory[rid]["deleted"] = True
            return True
        else:
            return False

    def insert(self, *columns):
        if self.table.index.btrees[0] is None:
            for i in range(len(columns)):
                self.table.index.create_index(i)

        if self.table.index.locate(0, columns[0]) is not None:
            return False
            
        if len(list(columns)) == self.table.num_columns:
            self.exclusive_lock.acquire()
            for col in columns:
                if col is None:
                    return False
            new_rid = self.table.new_base_rid()
            for i in range(len(columns)):
                if not self.table.index.btrees[i].has_key(columns[i]):
                    self.table.index.btrees[i].insert(columns[i], [new_rid])
                else:
                    val = self.table.index.btrees[i].get(columns[i])
                    val.append(new_rid)
            self.exclusive_lock.release()
            return self.table.write_new_record(Record(columns[INDIRECTION], new_rid, new_rid, 0, list(columns)), new_rid)
        else:
            return False

    def select(self, key, column, query_columns):
        if -1 < column <= self.table.num_columns == len(query_columns):
            # Follow no-wait 2PL locking
            if self.exclusive_lock.locked():
                return False
            self.shared_lock.acquire()
            rids = self.table.index.locate(column, key)
            record_return_list = []
            for rid in rids:
                selected_record = self.table.read_record(rid)
                if selected_record:
                    for i in range(len(query_columns)):
                        if query_columns[i] == 0:
                            selected_record.columns[i] = None
                        else:
                            continue
                    record_return_list.append(selected_record)
                else:
                    self.shared_lock.release()
                    return False
            self.shared_lock.release()
            return record_return_list
        else:
            return False

    def update(self, key, *columns):
        valid_rid = self.table.index.locate(0, key)[0]
        if valid_rid is None or list(columns)[0]:
            return False

        self.table.merge(valid_rid)
        current_record = self.table.read_record(valid_rid)
        self.table.index.update(key, current_record.columns, columns)

        if len(list(columns)) == self.table.num_columns and list(columns)[0] is None and valid_rid is not None:
            # Follow no-wait 2PL locking
            if self.exclusive_lock.locked():
                return False
            self.exclusive_lock.acquire()
            current_record = self.table.read_record(valid_rid)
            current_record_data = deepcopy(current_record.columns)
            schema_encoding_as_int = current_record.all_columns[SCHEMA_ENCODING_COLUMN]
            set_encode = 0
            for i in range(len(columns)):
                if columns[i] is not None:
                    current_record_data[i] = columns[i]
                    set_encode = schema_encoding_as_int | (1 << i)
                    continue
                elif not schema_encoding_as_int & (1 << i):
                    current_record_data[i] = 0  # 0 no entry in tail page

            self.table.update_record(Record(key, None, valid_rid, set_encode, current_record_data), valid_rid)
            self.exclusive_lock.release()
            return
        else:
            return False

    def sum(self, start_range, end_range, aggregate_column_index):
        if 0 <= aggregate_column_index <= self.table.num_columns \
                and start_range >= 0 and end_range >= 0:
            sum = 0
            temp = []
            all_keys_in_range = self.table.index.locate_range(start_range, end_range, 0)
            for rid in all_keys_in_range:
                sum += self.table.read_record(rid).columns[aggregate_column_index]
                temp.append(self.table.read_record(rid).columns[aggregate_column_index])
            return sum, temp
        else:
            return False

    def increment(self, key, column):
        r = self.select(key, self.table.key, [1] * self.table.num_columns)[0]
        if r is not False:
            updated_columns = [None] * self.table.num_columns
            updated_columns[column] = r[column] + 1
            u = self.update(key, *updated_columns)
            return u
        else:
            return False