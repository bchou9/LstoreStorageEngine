from lstore.table import Table, Record
from lstore.index import Index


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

    def insert(self, *columns) -> None:
        # columns = [key, 10, 10, 10, 10]
        # row-based = [[key, 10, 10, 10, 10], [key, 10, 10, 10, 10]]
        # col-based = [[key1, key2], [10, 10], [10, 10], [10, 10], [10, 10]]
        schema_encoding = '0' * self.table.num_columns

        # Add data to the corresponding columns
        for col in range(self.table.num_columns):
            self.table.data[col].extend(columns[col])
        return

    """
    # Read a record with specified key
    # :param key: the key value to select records based on
    # :param query_columns: what columns to return. array of 1 or 0 values.
    # Returns a list of Record objects upon success
    # Returns False if record locked by TPL
    # Assume that select will never be called on a key that doesn't exist
    """

    def select(self, index_key, column, query_columns) -> list:
        # EXAMPLE (M1_Tester): query.select(key, 0, [1, 1, 1, 1, 1])[0]
        # Get all the indices that matches the key
        all_index = []
        for index in range(len(self.table.data[column])):
            if self.table.data[column][index] == index_key:
                all_index.append(index)

        # Return all the records in the index  
        all_records = []
        for index in all_index:
            record = []
            for col in range(len(query_columns)):
                if query_columns[col] == 1:
                    record.append(self.table.data[col][index])
            all_records.append(record)

        return all_records
    
    """
    # Update a record with specified key and columns
    # Returns True if update is succesful
    # Returns False if no records exist with given key or if the target record cannot be accessed due to 2PL locking
    """

    def update(self, primary_key, *columns):
        pass

    """
    :param start_range: int         # Start of the key range to aggregate 
    :param end_range: int           # End of the key range to aggregate 
    :param aggregate_columns: int  # Index of desired column to aggregate
    # this function is only called on the primary key.
    # Returns the summation of the given range upon success
    # Returns False if no record exists in the given range
    """

    def sum(self, start_range, end_range, aggregate_column_index):
        pass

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
