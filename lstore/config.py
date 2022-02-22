PAGE_SIZE = 4096
PAGE_RECORD_SIZE = 8
BASE_PAGE_COUNT = 16
KEY_COLUMN = META_COLUMN_COUNT = 4
ENTRIES_PER_PAGE = int(PAGE_SIZE / PAGE_RECORD_SIZE)
ENTRIES_PER_PAGE_RANGE = ENTRIES_PER_PAGE * BASE_PAGE_COUNT
MAX_POOL_SIZE = 5

phyPGwrite        = lambda d, s, p, b, x, r: (s.page_ranges[p].base_pages[b].columns_list[x].write(d, r))
phyPGwrite4tailPG = lambda d, s, p, t, x, r: (s.page_ranges[p].tail_pages[t].columns_list[x].write(d, r))

