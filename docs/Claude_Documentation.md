# Code Analysis and Documentation - ContentExtractor

## Overview
This code implements a content extraction system that can extract the main article content from HTML pages. It's designed to filter out navigation, ads, footers, and other non-content elements while preserving important components like code blocks and instructional content.

## Issues Identified and Fixed

1. **Parameter Mismatch in `_extract_article_content`**:
   - The method was receiving a `self` parameter twice (once as `content_extractor` and once as the implicit `self`)
   - Fixed by properly using `content_extractor` throughout the method

2. **Missing Pattern Manager in ContentFormatter**:
   - The `pattern_manager` wasn't being properly passed to the ContentFormatter class
   - Added initialization to capture the pattern_manager in the constructor

3. **Code Block Preservation Issues**:
   - Improved the code block detection and preservation logic to handle nested elements properly

## Detailed Documentation

### Main Components

#### 1. `ContentExtractor` Class
The main class that orchestrates the content extraction process.

**Key Methods:**
- `extract(html_content, url)`: Entry point that processes HTML and returns structured content
- `_extract_from_html(html, url)`: Core extraction logic
- `_final_clean(element)`: Cleans up the extracted content
- Several methods for handling code blocks: `_mark_code_blocks`, `_enhance_code_blocks`, etc.

#### 2. `MetadataExtractor` Class
Extracts metadata like author, title, publication date from HTML.

**Key Properties:**
- `author`: Extracts the author from meta tags
- `title`: Gets the page title
- `published`: Attempts to find publication date in various formats
- `tags`: Extracts keywords/tags
- `description`: Gets page description

#### 3. `PatternManager` Class
Manages regex patterns used throughout the extraction process.

**Key Pattern Groups:**
- `negative_patterns`: Identifies elements to exclude (comments, navigation, etc.)
- `positive_patterns`: Identifies content elements (article, main content, etc.)
- `code_patterns`: Identifies code blocks for preservation
- `instruction_patterns`: Identifies instructional content

#### 4. `HtmlCleaner` Class
Performs initial cleaning of the HTML document.

**Key Methods:**
- `clean_page(soup)`: Removes unwanted elements while preserving code blocks
- `_mark_code_blocks(soup)`: Marks code blocks to prevent them from being removed
- `_preserve_instruction_blocks(soup)`: Identifies and preserves instructional content

#### 5. `ContentScorer` Class
Scores elements to identify the main content.

**Key Methods:**
- `_score_paragraphs(paragraphs, pattern_manager)`: Scores paragraphs and parent elements
- `_calculate_text_score(text)`: Calculates a score based on text characteristics
- `_select_best_candidate(candidates)`: Selects the highest scoring element

#### 6. `ContentFormatter` Class
Formats the extracted content for output.

**Key Methods:**
- `_extract_article_content(content_extractor, top_candidate, candidates, url)`: Builds the final content
- `_fix_links(content_extractor, element, base_url)`: Converts relative URLs to absolute

### Workflow

1. **Initialization**: Creates instances of all helper classes
2. **HTML Cleaning**: Removes scripts, styles, and other non-content elements
3. **Paragraph Scoring**: Analyzes paragraphs and scores potential content containers
4. **Content Selection**: Identifies the highest-scoring element as the main content
5. **Content Extraction**: Extracts the main content and relevant siblings
6. **Final Cleanup**: Removes empty elements, fixes links, and enhances code blocks
7. **Output Formatting**: Returns the content with metadata in a structured format

### Special Features

- **Code Block Preservation**: Carefully preserves code blocks during cleaning
- **Instruction Block Handling**: Identifies and preserves tutorial/instruction content
- **Link Fixing**: Converts relative URLs to absolute
- **Metadata Extraction**: Extracts metadata for the front matter
- **Error Handling**: Comprehensive try/except blocks for robustness

## Usage Example

```python
from content_extractor import ContentExtractor
from downloader import alt_downloader

url = "https://example.com/article"
page_content = alt_downloader(url)
extractor = ContentExtractor(debug=True)
result = extractor.extract(page_content, url)

print(f"Title: {result['title']}")
print(f"Content length: {len(result['content'])}")
print(result['front_matter'])
```

The code is now correctly structured and should work as intended for extracting content from HTML pages.