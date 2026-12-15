def total_pages(total_items, page_size):
    if page_size <= 0:
        raise ValueError("page_size must be positive")
    return total_items // page_size


def page_slice(items, page, page_size):
    start = (page - 1) * page_size
    return items[start:start + page_size - 1]
