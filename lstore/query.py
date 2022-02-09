# from lstore.table import Record
# from lstore.index import Index
from struct import pack, unpack
from copy import deepcopy
import time

class Query:
    """
    # Creates a Query object that can perform different queries on the specified table 
    Queries that fail must return False
    Queries that succeed should return the result or True
    Any query that crashes (due to exceptions) should return False
    """

    def __init__(self, table):
        self.table = table
        self.rid_generator = 0

    """
    # internal Method
    # Read a record with specified RID
    # Returns True upon successful deletion
    # Return False if record doesn't exist or is locked due to 2PL
    """

    def delete(self, primary_key):
        base_rid = self.table.index.locate(0, primary_key)
        if base_rid is None:
            return False
        base_rid = base_rid[0]

        base_page_range, base_page_offset, base_data_offset = self.table.page_directory[base_rid]

        self.table.all_page_range[base_page_range].delete_record(base_page_offset, base_data_offset)
        return

    """
    # Insert a record with specified columns
    # Return True upon succesful insertion
    # Returns False if insert fails for whatever reason
    """

    def insert(self, *columns) -> bool:
        # Turn everything into bytes
        schema_encoding = pack("!i", 0)
        timestamp = pack("!i", int(time.time()))
        indirection = pack("!i", 0)
        rid = pack("!i", self.rid_generator)
        
        # Insert record to page range
        cur_pr_ind = self.table.get_current_page_range()
        base_ind, base_offset = self.table.all_page_range[cur_pr_ind].insert_to_base(indirection, rid, timestamp, schema_encoding, columns)

        # Map rid to the location of the record = (Page Range Index, Base Page Index, Base Page Offset)
        self.table.page_directory[self.rid_generator] = (cur_pr_ind, base_ind, base_offset)
        
        # Create an index for this new rid
        for i in range(len(columns)):
            if not self.table.index.btrees[i].has_key(columns[i]):
                self.table.index.btrees[i].insert(columns[i], [self.rid_generator])
            else:
                val = self.table.index.btrees[i].get(columns[i])
                val.append(self.rid_generator)

        self.rid_generator += 1

        return True

    """
    # Read a record with specified key
    # :param index_value: the value of index you want to search
    # :param index_column: the column number of index you want to search based on
    # :param query_columns: what columns to return. array of 1 or 0 values.
    # Returns a list of Record objects upon success
    # Returns False if record locked by TPL
    # Assume that select will never be called on a key that doesn't exist
    """

    def select(self, index_value, index_column, query_columns):
        rids = deepcopy(self.table.index.locate(index_column, index_value))

        if rids is None:
            raise ValueError("Key does not exist in this table")

        # Consult with page directory

        data_locations = [self.table.page_directory[rids[i]] for i in range(len(rids))]

        # Retrieve data of all columns from all row
        all_queried_records = []
        for page_range, page_offset, data_offset in data_locations:
            all_queried_records.append(self.table.all_page_range[page_range].retrieve_record(page_offset, data_offset, query_columns))
        return all_queried_records

    """
    # Update a record with specified key and columns
    # Returns True if update is successful
    # Returns False if no records exist with given key or if the target record cannot be accessed due to 2PL locking
    """

    def update(self, primary_key, *columns) -> bool:
        # Example: record = query.select(key, 0, [1, 1, 1, 1, 1])[0]
        base_rid = self.table.index.locate(0, primary_key)
        if base_rid is None:
            return False
        base_rid = base_rid[0]

        base_page_range, base_page_offset, base_data_offset = self.table.page_directory[base_rid]

        column_encoded = ['0' if col is None else '1' for col in columns]
        schema_encoding = pack("!i", int(''.join(column_encoded)))
        timestamp = pack("!i", int(time.time()))
        indirection = pack("!i", base_rid)
        rid = pack("!i", self.rid_generator)

        tail_page_offset, tail_data_offset = self.table.all_page_range[base_page_range].update_record(indirection, rid, timestamp, schema_encoding, columns)
        self.table.all_page_range[base_page_range].merge_tail_with_base((base_page_offset, base_data_offset), (tail_page_offset, tail_data_offset))

        return True

    """
    :param start_range: int         # Start of the key range to aggregate 
    :param end_range: int           # End of the key range to aggregate 
    :param aggregate_columns: int  # Index of desired column to aggregate
    # this function is only called on the primary key.
    # Returns the summation of the given range upon success
    # Returns False if no record exists in the given range
    """

    def sum(self, start_range, end_range, aggregate_column_index) -> bool:
        # all_keys_in_range = [i for i in range(start_range, end_range + 1)]
        # # NOTE: if aggregate_index = 1, col_to_select = [0, 1, 0, 0, 0]
        column_to_select = [0 if i != aggregate_column_index else 1 for i in range(self.table.num_columns)]
        all_keys_in_range = self.table.index.locate_range(start_range, end_range, 0)

        all_locations_in_range = [self.table.page_directory[all_keys_in_range[i]] for i in range(len(all_keys_in_range))]
        all_values = []
        for location in all_locations_in_range:
            page_range, page_offset, data_offset = location
            all_values.append(self.table.all_page_range[page_range].retrieve_record(page_offset, data_offset, column_to_select).columns[0])
        if len(all_values) == 0:
            return False
        return sum(all_values)

    """
    incremenets one column of the record
    this implementation should work if your select and update queries already work
    :param key: the primary of key of the record to increment
    :param column: the column to increment
    # Returns True is increment is successful
    # Returns False if no record matches key or if target record is locked by 2PL.
    """

    def increment(self, key, column):
        r = self.select(key, self.table.key, [1] * self.table.num_columns)[0]
        if r is not False:
            updated_columns = [None] * self.table.num_columns
            updated_columns[column] = r[column] + 1
            u = self.update(key, *updated_columns)
            return u
        return False
