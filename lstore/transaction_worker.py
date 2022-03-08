from lstore.table import Table, Record
from lstore.index import Index
from lstore.config import GREEN, BOLD, UNDERLINE, END
import threading

class TransactionWorker:

    """
    # Creates a transaction worker object.
    """
    def __init__(self, transactions = []):
        self.stats = []
        self.transactions = transactions
        self.result = 0
        self.thread = None

    """
    Appends t to transactions
    """
    def add_transaction(self, t):
        self.transactions.append(t)

    """
    Runs all transaction as a thread
    """
    def run(self):
        self.thread = threading.Thread(target=self.__run)
        self.thread.daemon = False # Do not run it in the background
        self.thread.start()
        print(f"{BOLD}Worker Created:{END} Start running a worker")
        return
        # here you need to create a thread and call __run
    

    """
    Waits for the worker to finish
    """
    def join(self):
        print(f"{BOLD}{GREEN}Worker Finished:{END} Waiting for other workers... {UNDERLINE}(This may take some time){END}")
        self.thread.join()
        return


    def __run(self):
        for transaction in self.transactions:
            # each transaction returns True if committed or False if aborted
            self.stats.append(transaction.run())
        # stores the number of transactions that committed
        self.result = len(list(filter(lambda x: x, self.stats)))

