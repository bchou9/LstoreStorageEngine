import collections
from lstore.table import Table, Record
from lstore.index import Index
from struct import unpack
from copy import deepcopy

class Query:
    """
    # Creates a Query object that can perform different queries on the specified table 
    Queries that fail must return False
    Queries that succeed should return the result or True
    Any query that crashes (due to exceptions) should return False
    """

    def __init__(self, table):
        self.table = table
        pass

    """
    # internal Method
    # Read a record with specified RID
    # Returns True upon successful deletion
    # Return False if record doesn't exist or is locked due to 2PL
    """

    def delete(self, primary_key):

        pass

    """
    # Insert a record with specified columns
    # Return True upon succesful insertion
    # Returns False if insert fails for whatever reason
    """

    def insert(self, *columns) -> bool:
        # EXAMPLE: col-based = [Page1, Page2, Page3]

        schema_encoding = '0' * self.table.num_columns
        # TODO: Need to initialize start time, RID key.

        ### Insert record
        # Find which logical page is still available
        page_id = -1
        for p in range(len(self.table.base_page)):
            if self.table.base_page[p][0].has_capacity():
                page_id = p
        if page_id == -1:
            self.table.base_page.append(self.table.create_logical_page(self.table.num_columns, "base"))
            page_id = len(self.table.base_page) - 1
        # Find the available offset to write
        offset = -1
        for i in range(len(columns)):
            offset = self.table.base_page[page_id][i].write(columns[i])
        # Assign RID to the page directory
        rid = f"base-{page_id}+{offset}"
        self.table.page_directory[rid] = ("base", page_id, offset)
        # Create an index to rids
        # old approach with {}
        #for i in range(len(columns)):
        #    if columns[i] not in self.table.index.indices[i]:
        #        self.table.index.indices[i][columns[i]] = [rid]
        #    else:
        #        self.table.index.indices[i][columns[i]].append(rid)
        
        for i in range(len(columns)):
            if not self.table.index.btrees[i].has_key(columns[i]):
                self.table.index.btrees[i].insert(columns[i], [rid])
            else:
                val = self.table.index.btrees[i].get(columns[i])
                val.append(rid)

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
        BASE_PAGE = self.table.base_page
        TAIL_PAGE = self.table.tail_page
        # Example: record = query.select(key, 0, [1, 1, 1, 1, 1])[0]
        # rids = []
        # # Find where the records with the key_value are
        # for p_off in range(len(BASE_PAGE)):
        #     for d_off in range(BASE_PAGE[p_off][index_column].num_records):
        #         value = unpack("!i", BASE_PAGE[p_off][index_column].data[d_off * 4: d_off * 4 + 4])[0]
        #         if value == index_value:
        #             rids.append(self.table.page_directory[f"{BASE_PAGE[p_off][0].id}+{d_off}"])
        rids = deepcopy(self.table.index.locate(index_column, index_value))

        if rids is None:
            raise ValueError("Key does not exist in this table")

        # Consult with page directory

        data_locations = [self.table.page_directory[rids[i]] for i in range(len(rids))]

        # Retrieve data of all columns from all row
        all_queried_records = []
        for page_type, page_offset, data_offset in data_locations:
            queried_data = []
            if page_type == "base":
                for col in range(len(query_columns)):
                    if query_columns[col] == 1:
                        value = unpack("!i", BASE_PAGE[page_offset][col].data[data_offset * 4: data_offset * 4 + 4])[0]
                        queried_data.append(value)
            else:
                for col in range(len(query_columns)):
                    if query_columns[col] == 1:
                        value = unpack("!i", TAIL_PAGE[page_offset][col].data[data_offset * 4: data_offset * 4 + 4])[0]
                        queried_data.append(value)
            all_queried_records.append(Record(f"{page_type}-{page_offset}+{data_offset}",
                                              queried_data[0], queried_data))
        return all_queried_records

    """
    # Update a record with specified key and columns
    # Returns True if update is successful
    # Returns False if no records exist with given key or if the target record cannot be accessed due to 2PL locking
    """

    def update(self, primary_key, *columns) -> bool:
        # Example: record = query.select(key, 0, [1, 1, 1, 1, 1])[0]
        BASE_PAGE = self.table.base_page
        TAIL_PAGE = self.table.tail_page
        page_offset, data_offset = -1, -1

        # Find where the records with the key_value are
        # for p_off in range(len(BASE_PAGE)):
        #     for d_off in range(BASE_PAGE[p_off][0].num_records):
        #         value = unpack("!i", BASE_PAGE[p_off][0].data[d_off * 4: d_off * 4 + 4])[0]
        #         if value == primary_key:
        #             page_offset, data_offset = p_off, d_off

        # # Return False if primary_key can't be found
        # if page_offset == -1 or data_offset == -1:
        #     return False

        # # Get all the values and update it
        # rid = f"{BASE_PAGE[page_offset][0].id}+{data_offset}"
        
        rid = self.table.index.locate(0, primary_key)
        if rid is None:
            return False
        rid = rid[0]
        updated_values = []
        data_location = self.table.page_directory[rid]
        page_type, cur_p_off, cur_d_off = data_location
        for col in range(len(columns)):
            if columns[col] is not None:
                updated_values.append(columns[col])
            else:
                if page_type == "base":
                    updated_values.append(
                        unpack("!i", BASE_PAGE[cur_p_off][col].data[cur_d_off * 4: cur_d_off * 4 + 4])[0])
                else:
                    updated_values.append(
                        unpack("!i", TAIL_PAGE[cur_p_off][col].data[cur_d_off * 4: cur_d_off * 4 + 4])[0])

        # Append it to the tail page
        new_p_off = -1
        new_d_off = -1
        for p in range(len(TAIL_PAGE)):
            if TAIL_PAGE[p][0].has_capacity():
                new_p_off = p
                for col in range(len(updated_values)):
                    new_d_off = TAIL_PAGE[p][col].write(updated_values[col])
        # Ran out of pages, have to create new one
        if new_p_off == -1 or new_d_off == -1:
            self.table.tail_page.append(self.table.create_logical_page(self.table.num_columns, "tail"))
            new_p_off = len(self.table.tail_page) - 1
            for col in range(len(updated_values)):
                new_d_off = TAIL_PAGE[new_p_off][col].write(updated_values[col])

        # Update RID
        self.table.page_directory[rid] = ("tail", new_p_off, new_d_off)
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
        # column_to_select = [0 if i != aggregate_column_index else 1 for i in range(self.table.num_columns)]
        BASE_PAGE = self.table.base_page
        TAIL_PAGE = self.table.tail_page
        all_keys_in_range = self.table.index.locate_range(start_range, end_range, 0)
        # Consult with page directory
        # for i in range(len(all_keys_in_range)):
        #     all_keys_in_range[i] = self.table.page_directory[all_keys_in_range[i]]

        all_locations_in_range = [self.table.page_directory[all_keys_in_range[i]] for i in range(len(all_keys_in_range))]
        all_values = []
        for key in all_locations_in_range:
            page_type, p_off, d_off = key
            if page_type == "head":
                all_values.append(unpack("!i", BASE_PAGE[p_off][aggregate_column_index].data[d_off * 4: d_off * 4 + 4])[0])
            else:
                all_values.append(unpack("!i", TAIL_PAGE[p_off][aggregate_column_index].data[d_off * 4: d_off * 4 + 4])[0])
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
