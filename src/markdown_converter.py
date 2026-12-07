""" markdown_converter.py (Markdown Converter):

    Responsibility: Takes the structured data from the parser and converts it into a Markdown string formatted for Obsidian. Handles linking images, 
    formatting headings, adding metadata to the frontmatter, etc.
    
    Why: Isolates the Markdown formatting logic. Makes it easier to customize the output format without changing the parsing or data extraction logic. 
    Centralizes the Obsidian-specific formatting rules.

"""
from markdownify import markdownify as md
import re
from datetime import datetime


def clean_markdown(markdown_text):
    # Clean up excessive whitespace
    # 1. Remove trailing whitespace from each line
    cleaned_text = re.sub(r' +\n', '\n', markdown_text)
    # 2. Replace 3+ newlines with 2
    cleaned_text = re.sub(r'\n{3,}', '\n\n', cleaned_text)
    # 3. Remove excessive spaces (more than 2 consecutive spaces)
    cleaned_text = re.sub(r' {3,}', '  ', cleaned_text)
    # 4. Ensure proper spacing around headers
    cleaned_text = re.sub(r'\n(#+) ', r'\n\n\1 ', cleaned_text)
    return cleaned_text

def create_markdown_body(article_text):
    try:
        # Convert HTML to Markdown
        markdown_text = md(str(article_text), heading_style="ATX", bullets="-", 
                        code_language="", strip=["script", "style"])
        
        cleaned_text = clean_markdown(markdown_text)

        return cleaned_text
    except Exception as e:
        print(f"Error converting to markdown: {e}")
        return ""



def create_markdown(data):

    markdown_body = create_markdown_body(data['article_text'])
    clipped = datetime.now().strftime("%Y-%m-%d")

    markdown = (
        '---\n'
        f'category: "[[Clippings]]"\n'
        f'author: "{data['author']}"\n'
        f'title: "{data['title']}"\n'
        f'source: {data['url']}\n'
        f'clipped: {clipped}\n'
        f'published: {data['published']}\n'
        # f'topics: {data['topics']}\n'
        f'tags: {data['tags']}\n'
        '---\n'
        f'{markdown_body}'
        )
    
    return markdown