import json


def read_json_to_list(file_path):
    """Read a JSON word file and return every word as one flat list of strings."""
    with open(file_path, "r", encoding="utf-8") as json_file:
        data = json.load(json_file)

    # the file may be a plain list, or a dict whose values are lists / strings
    if isinstance(data, list):
        return [str(w) for w in data]

    string_list = []
    for value in data.values():
        if isinstance(value, list):
            string_list.extend(str(v) for v in value)
        else:
            string_list.append(str(value))
    return string_list
