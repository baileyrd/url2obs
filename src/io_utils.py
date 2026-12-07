import hashlib
import itertools
import os
import pickle
import re
from typing import Iterator
from urllib.parse import urlsplit

MAX_NAME_LENGTH = 100
RESERVED_NAMES = {"CON", "PRN", "AUX", "NUL", *(f"{d}{n}" for d in ("COM", "LPT") for n in range(1, 10))}


def save_pickle(data, name = 'data'):
    pickle_name = name + '.pickle'
    with open(pickle_name, 'wb') as file:
        pickle.dump(data, file)

def open_pickle(pickle_file = 'data.pickle'):
    with open(pickle_file, 'rb') as file:
        loaded_data = pickle.load(file)
    return loaded_data

def save_file(name, data):
    with open(name, 'wb') as file:
        # print(data)
        file.write(data.encode('utf-8'))

def sanitize_filename(title: str) -> str:
    """Make a title safe as a file name stem; may return an empty string."""
    name = re.sub(r"\s+", " ", title)
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f\x7f-\x9f]', "", name)
    name = re.sub(r" {2,}", " ", name).strip(" .")
    name = name[:MAX_NAME_LENGTH].rstrip(" .")
    if name.split(".")[0].strip().upper() in RESERVED_NAMES:
        return f"_{name}"
    return name

def url_slug(url: str) -> str:
    """Build a file name stem from a URL, for pages without a title."""
    parts = urlsplit(url)
    slug = re.sub(r"[^A-Za-z0-9]+", "-", f"{parts.netloc} {parts.path} {parts.query}")
    return slug[:MAX_NAME_LENGTH].strip("-") or "page"

def _candidate_names(stem: str, url: str) -> Iterator[str]:
    """Yield the plain name, then names made distinct by a URL hash."""
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:8]
    yield f"{stem}.md"
    yield f"{stem} {digest}.md"
    for number in itertools.count(2):
        yield f"{stem} {digest}-{number}.md"

def save_markdown(data, markdown, output_dir = 'test'):
    """Save markdown under a safe name without overwriting any file."""
    os.makedirs(output_dir, exist_ok=True)
    stem = sanitize_filename(data.get('title') or '') or url_slug(data['url'])
    for filename in _candidate_names(stem, data['url']):
        filepath = os.path.join(output_dir, filename)
        try:
            with open(filepath, 'x', encoding='utf-8') as f:
                f.write(markdown)
        except FileExistsError:
            continue
        return filepath

def save_html(VERSION, data):
    # Save to file for inspection
    with open(f'extracted_content_{VERSION}.html', 'w', encoding='utf-8') as f:
        f.write(f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>{data['title']}</title>
            <style>
                body {{ 
                    font-family: Georgia, serif; 
                    line-height: 1.6; 
                    max-width: 800px; 
                    margin: 0 auto; 
                    padding: 20px; 
                    color: #333;
                }}
                
                img {{ 
                    max-width: 100%; 
                    height: auto; 
                    margin: 10px 0;
                }}
                
                /* Code block styling */
                pre, code, .content-extractor-pre, .content-extractor-code {{ 
                    font-family: Consolas, Monaco, 'Andale Mono', 'Ubuntu Mono', monospace;
                    background-color: #f5f5f5;
                    border: 1px solid #ddd;
                    border-radius: 4px;
                    padding: 10px;
                    overflow-x: auto;
                    font-size: 14px;
                    line-height: 1.4;
                    white-space: pre;
                }}
                
                code {{ 
                    padding: 2px 5px;
                    background-color: #f5f5f5;
                    border-radius: 3px;
                }}
                
                pre code {{
                    padding: 0;
                    border: none;
                    background-color: transparent;
                }}
                
                /* Instruction/Prompt styling */
                .prompt, [data-content-type="instruction"] {{
                    background-color: #f8f9fa;
                    border-left: 4px solid #007bff;
                    padding: 15px;
                    margin: 20px 0;
                    border-radius: 0 4px 4px 0;
                }}
                
                /* Lists in prompts */
                .prompt ul, [data-content-type="instruction"] ul {{
                    padding-left: 20px;
                }}
                
                /* Paragraphs in prompts */
                .prompt p, [data-content-type="instruction"] p {{
                    margin: 10px 0;
                }}
            </style>
        </head>
        <body>
            <h1>{data['title']}</h1>
            <div class="source">Source: <a href="{data['url']}">{data['url']}</a></div>
            {data['content']}
        </body>
        </html>
        """)
    print("Content saved to extracted_content.html")

    