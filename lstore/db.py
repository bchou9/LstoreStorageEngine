# from msilib.schema import tables
from collections import OrderedDict
import os
from pickle import load, dump

from lstore.table import Table

class Database():

    def __init__(self):
        self.tables = []
        self.buffer_pool = OrderedDict()
        self.db_path = "./db"
        pass

    # Not required for milestone1
    def open(self, db_path):
        # Initialize DB path
        self.db_path = db_path

        if os.path.isdir(db_path):
            # Load all the tables
            db_config = open(f"{self.db_path}/db.bin", "rb")
            all_tables = load(db_config)
            self.tables = all_tables
            for tb in self.tables:
                for pr in range(len(tb.page_ranges)):
                    page_range = open(f"{self.db_path}/{tb.name}-{pr}.bin", "rb")
                    tb.load_page_range(tb.page_ranges[pr], page_range)
        else:
            # If the database doesn't exist, create a folder for it
            os.mkdir(db_path) 
        return

    def close(self):
        # Save all the tables
        for tb in self.tables:
            # Save all page ranges in a table
            for pr in range(len(tb.page_ranges)):
                save_file = open(f"{self.db_path}/{tb.name}-{pr}.bin", "wb+")
                tb.save_page_range(tb.page_ranges[pr], save_file)

        # Clean up the buffer pool
        self.buffer_pool.clear()

        # Save all the DB configs: table names
        db_config = open(f"{self.db_path}/db.bin", "wb+")
        dump(self.tables, db_config)

        # Remove all the tables from DB
        self.tables.clear()
        return

    """
    # Creates a new table
    :param name: string         #Table name
    :param num_columns: int     #Number of Columns: all columns are integer
    :param key: int             #Index of table key in columns
    """
    def create_table(self, name, num_columns, key_index):
        table = Table(name, num_columns, key_index, self.buffer_pool)
        self.tables.append(table)
        return table

    """
    # Deletes the specified table
    """
    def drop_table(self, name):
        for i in range(len(self.tables)):
            if self.tables[i].name == name:
                self.tables.pop(i)
                return
        
        raise KeyError(f"Table [{name}] does not exist in the database")

    """
    # Returns table with the passed name
    """
    def get_table(self, name):
        for i in range(len(self.tables)):
            if self.tables[i].name == name:
                return self.tables[i]
        
        raise KeyError(f"Table [{name}] does not exist in the database")
