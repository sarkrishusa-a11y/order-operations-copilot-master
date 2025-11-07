import re


def extract_json(text: str) -> str:
    """
    Given a string like:
      ```json
      [ { … }, … ]
      ```
    extract the [...]-block, or return the original text if no fences found.
    """
    m = re.search(r"```(?:json)?\s*([\s\S]+?)```", text)
    return m.group(1).strip() if m else text.strip()
