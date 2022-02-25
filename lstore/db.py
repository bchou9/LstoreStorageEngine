from lstore.table import Table
from lstore.bufferpool import *
import os
import pickle


class Database:
    def __init__(self):
        # store tables in a dictionary
        self.table_directory = {}
        self.tables = {}
        self.bufferpool = None
        self.root_name = None

    def open(self, path):
        self.bufferpool = Bufferpool(path)
        if not os.path.isdir(path):
            self.root_name = path
            os.mkdir(path)
        else:
            for entry in os.scandir(path):
                if entry.name == "table_directory.pkl":  # grab the table directory
                    with open(f"{path}/table_directory.pkl", "rb") as pkl_file:
                        self.table_directory = pickle.load(pkl_file)
            self.root_name = path
            for table_name in self.table_directory:
                path_table = self.table_directory[table_name].get("table_path_name")
                temp_table = Table(table_name, self.table_directory[table_name].get("num_columns"),\
                                   self.table_directory[table_name].get("key"), \
                                   path_table, \
                                   self.bufferpool, \
                                   False)
                with open(f"{path_table}/page_directory.pkl", "rb") as page_directory:
                    temp_table.page_directory = pickle.load(page_directory)
                page_directory.close()

                temp_table.populate_data_members(temp_table.page_directory["table_data"])

                # read index from disk
                with open(f"{path_table}/indices.pkl", "rb") as stored_index:
                    temp_table.index = pickle.load(stored_index)
                self.tables[table_name] = temp_table


    def close(self):
        """
        Close checks all the dirty bits and writes updates back to disk; saves page_directories and indexes as
        json files
        """
        table_directory_file = open(f"{self.root_name}/table_directory.pkl", "wb")
        pickle.dump(self.table_directory, table_directory_file)
        table_directory_file.close()

        for table_info in self.table_directory.values():
            table = self.tables[table_info.get("name")]
            table.record_lock = None
            table.close_table_page_directory()
            index_file = open(f"{table.table_path}/indices.pkl", "wb")
            pickle.dump(table.index, index_file)
            index_file.close()

        self.bufferpool.commit_all_frames()
        return True

    def create_table(self, name: str, num_columns: int, key: int) -> Table:
        if not os.path.isdir(f"{self.root_name}/{name}"):
            os.mkdir(f"{self.root_name}/{name}")
        else:
            raise Exception(f"Sorry the name {name} is already taken")
        
        table = Table(name, num_columns, key, f"{self.root_name}/{name}", self.bufferpool)
        self.tables[name] = table

        # Add table information to table directory
        self.table_directory[name] = {
            "name": name,
            "table_path_name": f"{self.root_name}/{name}",
            "num_columns": num_columns,
            "key": key
        }
        return table

    def get_table(self, name):
        #print(f'tables = {self.tables}')
        return self.tables[name]
