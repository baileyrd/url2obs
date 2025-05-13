import requests
from bs4 import BeautifulSoup
import re
from collections import defaultdict
import math
import logging
import traceback
from urllib.parse import urljoin

VERSION = '08'

class CommonFunctions:
    def __init__(self, debug=False):
        self.debug = debug
        if debug:
            logging.basicConfig(level=logging.DEBUG)
            
    def preserve_instruction_blocks(self, soup): # -> HtmlCleaner  # -> ContentFormatter
        """Identify and mark instruction/prompt blocks for preservation."""
        try:
            # Find prompt divs
            for div in soup.find_all('div', class_='prompt'):
                div['data-content-extractor-preserve'] = 'true'
                div['data-content-type'] = 'instruction'
                
                # Also preserve all code blocks inside
                for pre in div.find_all('pre'):
                    pre['data-content-extractor-preserve'] = 'true'
                    pre['data-content-type'] = 'code'
                    
                for code in div.find_all('code'):
                    code['data-content-extractor-preserve'] = 'true'
                    code['data-content-type'] = 'code'
                    
            # Find other instruction-like blocks (tutorials, exercises, etc.)
            instruction_patterns = [
                re.compile(r'instruction|prompt|exercise|tutorial|task|assignment', re.I)
            ]
            
            for div in soup.find_all(['div', 'section']):
                classes = div.get('class', [])
                if isinstance(classes, list):
                    class_str = ' '.join(classes)
                else:
                    class_str = str(classes)
                    
                if any(pattern.search(class_str) for pattern in instruction_patterns):
                    div['data-content-extractor-preserve'] = 'true'
                    div['data-content-type'] = 'instruction'
                    
                    # Also preserve all code blocks inside
                    for pre in div.find_all('pre'):
                        pre['data-content-extractor-preserve'] = 'true'
                        pre['data-content-type'] = 'code'
                        
                    for code in div.find_all('code'):
                        code['data-content-extractor-preserve'] = 'true'
                        code['data-content-type'] = 'code'
        except Exception as e:
            if self.debug:
                logging.error(f"Error preserving instruction blocks: {e}")

    def mark_code_blocks(self, soup): # -> HtmlCleaner # -> ContentFormatter
        """Mark code blocks to preserve them during cleaning."""
        try:
            # Mark by tag name
            for tag_name in self.preserve_tags:
                for tag in soup.find_all(tag_name):
                    tag['data-content-extractor-preserve'] = 'true'
            
            # Mark by class or id
            for tag in soup.find_all(True):
                classes = tag.get('class', [])
                tag_id = tag.get('id', '')
                
                class_str = ' '.join(classes) if isinstance(classes, list) else str(classes)
                id_str = str(tag_id) if tag_id else ''
                
                attr_str = f"{class_str} {id_str}".strip()
                
                if attr_str and any(pattern.search(attr_str) for pattern in self.code_patterns):
                    tag['data-content-extractor-preserve'] = 'true'
                    
        except Exception as e:
            if self.debug:
                logging.error(f"Error in _mark_code_blocks: {e}")

    def unmark_code_blocks(self, soup): # -> HtmlCleaner # -> ContentFormatter
        """Remove the preservation markers."""
        try:
            for tag in soup.find_all(attrs={'data-content-extractor-preserve': 'true'}):
                del tag['data-content-extractor-preserve']
        except Exception as e:
            if self.debug:
                logging.error(f"Error in _unmark_code_blocks: {e}")


class ContentExtractor:
    """Main content extraction class that orchestrates the extraction process."""
    
    def __init__(self, debug=False):
        self.debug = debug
        if debug:
            logging.basicConfig(level=logging.DEBUG)
            
        self.html_cleaner = HtmlCleaner(debug=debug)
        self.content_scorer = ContentScorer(debug=debug)
        self.content_formatter = ContentFormatter(debug=debug)
    
    def extract(self, url):
        """Extract the main content from a URL."""
        try:
            html = self._fetch_url(url)
            return self._extract_from_html(html, url)
        except Exception as e:
            if self.debug:
                logging.error(f"Error in extract: {e}")
                logging.error(traceback.format_exc())
            return {
                'title': 'Error',
                'content': f"<div class='error'>Failed to extract content: {str(e)}</div>",
                'url': url
            }
    
    def _fetch_url(self, url):
        """Fetch the HTML content from a URL."""
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        return response.text
    
    def _extract_from_html(self, html, url):
        """Extract the main content from HTML."""
        try:
            soup = BeautifulSoup(html, 'html.parser')
            
            # Clean the page
            self.html_cleaner.clean_page(soup)
            
            # Get the title
            title = self._extract_title(soup)
            
            # Find all paragraphs
            paragraphs = soup.find_all('p')
            
            # Score all potential parent elements
            candidates = self.content_scorer.score_paragraphs(paragraphs)
            
            # Find the best candidate
            top_candidate = self.content_scorer.select_best_candidate(candidates)
            
            # Extract the article content
            article_content = self._extract_article_content(top_candidate, candidates, url)
            
            return {
                'title': title,
                'content': article_content,
                'url': url
            }
        except Exception as e:
            if self.debug:
                logging.error(f"Error in _extract_from_html: {e}")
                logging.error(traceback.format_exc())
            return {
                'title': 'Error',
                'content': f"<div class='error'>Failed to extract content: {str(e)}</div>",
                'url': url
            }
    
    def _extract_title(self, soup): # -> Metadata
        """Extract the title of the article."""
        try:
            # Try to find the most relevant title
            # First check for article/h1 in main content
            article = soup.find('article')
            if article and article.find('h1'):
                return article.find('h1').get_text(strip=True)
            
            # Then check for any h1
            h1 = soup.find('h1')
            if h1:
                return h1.get_text(strip=True)
            
            # Fall back to the title tag
            title_tag = soup.title
            if title_tag:
                return title_tag.get_text(strip=True)
        except Exception as e:
            if self.debug:
                logging.error(f"Error in _extract_title: {e}")
        
        return "Untitled Article"
    
    def _extract_article_content(self, top_candidate, candidates, url):
        """Extract the article content based on the top candidate."""
        # Create a new div to hold the content
        article = BeautifulSoup('<div class="extracted-content"></div>', 'html.parser')
        article_div = article.div
        
        try:
            # Check if we have a valid top candidate
            if not top_candidate or 'element' not in top_candidate or top_candidate['element'] is None:
                if self.debug:
                    logging.debug("No top candidate found, returning empty content")
                article_div.append(BeautifulSoup('<p>No content could be extracted.</p>', 'html.parser').p)
                return str(article_div)
            
            # Get a score threshold based on the top candidate
            threshold = max(10, top_candidate.get('score', 0) * 0.2)
            
            # Add the top candidate - safely handle copying
            element = top_candidate['element']
            if element:
                # Try direct append first (safer than copy which might fail)
                try:
                    if hasattr(element, 'copy') and callable(element.copy):
                        copied_element = element.copy()
                        # Fix image links before appending
                        self.content_formatter.fix_links(copied_element, url)
                        article_div.append(copied_element)
                    else:
                        # Fallback: convert to string and parse back
                        element_html = str(element)
                        parsed_element = BeautifulSoup(element_html, 'html.parser')
                        # Fix image links
                        self.content_formatter.fix_links(parsed_element, url)
                        article_div.append(parsed_element)
                except Exception as e:
                    if self.debug:
                        logging.error(f"Error appending element: {e}")
                    # Another fallback approach
                    try:
                        element_html = str(element)
                        temp_soup = BeautifulSoup(element_html, 'html.parser')
                        # Fix image links
                        self.content_formatter.fix_links(temp_soup, url)
                        for child in temp_soup.contents:
                            article_div.append(child)
                    except Exception as e2:
                        if self.debug:
                            logging.error(f"Error in fallback append: {e2}")
                        # Last resort
                        article_div.string = element.get_text(strip=True)
            
            # Consider adding siblings of the top candidate
            if element and hasattr(element, 'find_next_siblings'):
                siblings = element.find_next_siblings()
                if siblings:
                    for sibling in siblings:
                        try:
                            # Skip unlikely tags
                            if sibling.name in self.html_cleaner.unlikely_tags:
                                continue
                            
                            # Check if it's a good candidate
                            sibling_id = id(sibling)
                            if sibling_id in candidates and candidates[sibling_id]['score'] >= threshold:
                                if hasattr(sibling, 'copy') and callable(sibling.copy):
                                    copied_sibling = sibling.copy()
                                    # Fix image links
                                    self.content_formatter.fix_links(copied_sibling, url)
                                    article_div.append(copied_sibling)
                                else:
                                    # Fallback method
                                    sibling_html = str(sibling)
                                    parsed_sibling = BeautifulSoup(sibling_html, 'html.parser')
                                    # Fix image links
                                    self.content_formatter.fix_links(parsed_sibling, url)
                                    article_div.append(parsed_sibling)
                        except Exception as e:
                            if self.debug:
                                logging.error(f"Error adding sibling: {e}")
        
        except Exception as e:
            if self.debug:
                logging.error(f"Error in _extract_article_content: {e}")
            article_div.append(BeautifulSoup(f'<p>Error extracting content: {e}</p>', 'html.parser').p)
        
        # Clean up the final content
        self.content_formatter.final_clean(article_div)

        # Ensure code blocks have preserved whitespace
        self.content_formatter.preserve_code_whitespace(article_div)

        # Get the HTML content
        html_content = str(article_div)
        
        # Fix any problematic code blocks
        fixed_html = self.content_formatter.fix_problematic_code_blocks(html_content)
        
        return fixed_html


class HtmlCleaner:
    """
    The HtmlCleaner class is responsible for:
        1. Defining patterns for identifying positive content, negative content, and code blocks
        2. Cleaning the HTML by removing unwanted elements while preserving important content
        3. Marking and preserving code blocks and instruction sections
        4. Managing the list of tags that should be ignored or preserved

    The class has four main methods:
        clean_page: The main method that orchestrates the cleaning process
        _mark_code_blocks: Marks code blocks to preserve them during cleaning
        _unmark_code_blocks: Removes the preservation markers after cleaning
        _preserve_instruction_blocks: Identifies and marks instruction/prompt blocks

    This class encapsulates all the HTML cleaning logic that was previously mixed in with 
    other functionality in the original implementation.
    """
    
    def __init__(self, debug=False):
        self.common = CommonFunctions()
        self.debug = debug
        
        self.negative_patterns = [
            re.compile(r'comment|meta|footer|footnote|foot|header|menu|sidebar|navigation|nav|banner|ad-', re.I),
            re.compile(r'combx|disqus|comment|community|share|extra|rss|shoutbox|sponsor', re.I),
            re.compile(r'hidden|social|widget|related|recommended|popular', re.I)
        ]
        
        self.positive_patterns = [
            re.compile(r'article|body|content|entry|main|page|post|text|blog|story', re.I),
            re.compile(r'column|main|shadow', re.I)
        ]
        
        # Code block patterns - used to identify and preserve code blocks
        self.code_patterns = [
            re.compile(r'code|pre|syntax|highlight|snippet|gist|codeblock', re.I)
        ]
        
        # Tags that should be ignored
        self.unlikely_tags = {'aside', 'footer', 'nav', 'menu', 'style', 'script', 'head', 'iframe', 'noscript'}
        
        # Always preserve these tags (don't clean inside them)
        self.preserve_tags = {'pre', 'code'}
    
    def clean_page(self, soup):
        """Remove unwanted elements from the page but preserve code blocks."""
        try:
            # First, mark code blocks to preserve them
            self.common.mark_code_blocks(soup)

            # Also mark instruction/prompt blocks
            self.common.preserve_instruction_blocks(soup)
            
            # Remove script, style, etc.
            for tag_name in ['script', 'style', 'noscript']:
                for tag in soup.find_all(tag_name):
                    tag.decompose()
            
            # Remove elements with unlikely tags, but preserve code blocks
            for tag_name in self.unlikely_tags:
                for tag in soup.find_all(tag_name):
                    # Skip if it's a code block or contains code blocks
                    if tag.get('data-content-extractor-preserve'):
                        continue
                    if tag.find(lambda t: t.get('data-content-extractor-preserve')):
                        continue
                    tag.decompose()
            
            # Remove elements with unlikely class/id names, but preserve code blocks
            for tag in soup.find_all(True):  # Find all elements with any name
                try:
                    # Skip if it's a code block or contains code blocks
                    if tag.get('data-content-extractor-preserve'):
                        continue
                    if tag.find(lambda t: t.get('data-content-extractor-preserve')):
                        continue
                    
                    # Safely check class and id attributes
                    classes = tag.get('class', [])
                    tag_id = tag.get('id', '')
                    
                    # Convert classes to string if it's a list
                    class_str = ' '.join(classes) if isinstance(classes, list) else str(classes)
                    id_str = str(tag_id) if tag_id else ''
                    
                    # Combine for pattern matching
                    attr_str = f"{class_str} {id_str}".strip()
                    
                    # Check if it matches negative patterns and not positive patterns
                    if attr_str and any(pattern.search(attr_str) for pattern in self.negative_patterns):
                        if not any(pattern.search(attr_str) for pattern in self.positive_patterns):
                            if not any(pattern.search(attr_str) for pattern in self.code_patterns):
                                if self.debug:
                                    logging.debug(f"Removing element with attributes: {attr_str}")
                                tag.decompose()
                except Exception as e:
                    if self.debug:
                        logging.error(f"Error cleaning tag: {e}")
                    continue
                    
            # Remove the preservation markers
            self.common.unmark_code_blocks(soup)
        except Exception as e:
            if self.debug:
                logging.error(f"Error in clean_page: {e}")
                

class ContentScorer:
    """
    The ContentScorer class is responsible for:
        1. Scoring paragraphs and their parent elements to identify the main content
        2. Calculating text scores based on characteristics like length, commas, quotes, etc.
        3. Selecting the best candidate element based on the scores

    The class has three main methods:

        score_paragraphs: Scores paragraphs and their parent elements
        _calculate_text_score: Calculates a score for text based on its characteristics
        select_best_candidate: Selects the best candidate based on scores

    This class encapsulates all the content scoring logic that was previously mixed in 
    with other functionality in the original implementation. It's responsible for the 
    core algorithm that identifies which part of the page contains the main article content.
    """
    
    def __init__(self, debug=False):
        self.debug = debug
        
        self.positive_patterns = [
            re.compile(r'article|body|content|entry|main|page|post|text|blog|story', re.I),
            re.compile(r'column|main|shadow', re.I)
        ]
    
    def score_paragraphs(self, paragraphs):
        """Score paragraphs and their parent elements."""
        candidates = defaultdict(lambda: {'score': 0, 'element': None})
        
        try:
            for paragraph in paragraphs:
                try:
                    # Skip if empty or too short
                    text = paragraph.get_text(strip=True)
                    if len(text) < 25:
                        continue
                    
                    # Calculate paragraph score based on text characteristics
                    para_score = self._calculate_text_score(text)
                    
                    # Find parent elements to score
                    parent = paragraph.parent
                    for i in range(3):  # Check up to 3 levels of parents
                        if not parent:
                            break
                            
                        # Skip if parent is unlikely to be content
                        if parent.name in {'aside', 'footer', 'nav', 'menu', 'style', 'script', 'head', 'iframe', 'noscript'}:
                            parent = parent.parent
                            continue
                        
                        # Get attributes for scoring
                        parent_id = id(parent)
                        if candidates[parent_id]['element'] is None:
                            candidates[parent_id]['element'] = parent
                        
                        # Add paragraph score to parent score
                        candidates[parent_id]['score'] += para_score
                        
                        # Bonus for positive class/id names
                        try:
                            classes = parent.get('class', [])
                            tag_id = parent.get('id', '')
                            
                            # Convert classes to string if it's a list
                            class_str = ' '.join(classes) if isinstance(classes, list) else str(classes)
                            id_str = str(tag_id) if tag_id else ''
                            
                            # Combine for pattern matching
                            attr_str = f"{class_str} {id_str}".strip()
                            
                            if attr_str and any(pattern.search(attr_str) for pattern in self.positive_patterns):
                                candidates[parent_id]['score'] += 25
                        except Exception:
                            pass
                        
                        # Move up to next parent
                        parent = parent.parent
                except Exception as e:
                    if self.debug:
                        logging.error(f"Error scoring paragraph: {e}")
                    continue
        except Exception as e:
            if self.debug:
                logging.error(f"Error in score_paragraphs: {e}")
        
        return candidates
    
    def _calculate_text_score(self, text):
        """Calculate a score for text based on its characteristics."""
        try:
            score = 1
            
            # Longer text gets higher score
            score += min(math.floor(len(text) / 100), 3)
            
            # Text with commas is likely to be content
            score += text.count(',') * 3
            
            # Text with quotes might be content
            score += text.count('"') * 2
            
            # Presence of periods indicates sentences
            score += min(text.count('.'), 5) * 2
            
            return score
        except Exception as e:
            if self.debug:
                logging.error(f"Error in _calculate_text_score: {e}")
            return 1
    
    def select_best_candidate(self, candidates):
        """Select the best candidate based on scores."""
        try:
            if not candidates:
                if self.debug:
                    logging.debug("No candidates found")
                return {'element': None, 'score': 0}
                
            # Find the highest scoring element
            sorted_candidates = sorted(
                [{'id': k, 'element': v['element'], 'score': v['score']} 
                 for k, v in candidates.items()], 
                key=lambda x: x['score'], 
                reverse=True
            )
            
            if self.debug and sorted_candidates:
                logging.debug(f"Top candidate score: {sorted_candidates[0]['score']}")
            
            return sorted_candidates[0] if sorted_candidates else {'element': None, 'score': 0}
        except Exception as e:
            if self.debug:
                logging.error(f"Error in select_best_candidate: {e}")
            return {'element': None, 'score': 0}


class ContentFormatter:
    """
    The ContentFormatter class is responsible for:
        1. Formatting and enhancing the extracted content
        2. Fixing relative URLs to make them absolute
        3. Performing final cleaning of the content
        4. Preserving and enhancing code blocks
        5. Handling instruction/prompt blocks
        6. Fixing problematic code blocks

    The class has several methods:
        fix_links: Fixes relative URLs in images and links to make them absolute
        final_clean: Performs final cleaning on the extracted content
        _mark_code_blocks: Marks code blocks to preserve them during cleaning
        _unmark_code_blocks: Removes the preservation markers
        _preserve_instruction_blocks: Identifies and marks instruction/prompt blocks
        `enhance_code
    """
    
    def __init__(self, debug=False):
        self.debug = debug
        self.common = CommonFunctions()
        
        self.negative_patterns = [
            re.compile(r'comment|meta|footer|footnote|foot|header|menu|sidebar|navigation|nav|banner|ad-', re.I),
            re.compile(r'combx|disqus|comment|community|share|extra|rss|shoutbox|sponsor', re.I),
            re.compile(r'hidden|social|widget|related|recommended|popular', re.I)
        ]
        
        self.code_patterns = [
            re.compile(r'code|pre|syntax|highlight|snippet|gist|codeblock', re.I)
        ]
    
    def fix_links(self, element, base_url):
        """Fix relative URLs in images and links to make them absolute."""
        if not base_url:
            return
            
        try:
            # Fix image sources
            for img in element.find_all('img'):
                if img.get('src'):
                    img['src'] = urljoin(base_url, img['src'])
                # Some sites use data-src for lazy loading
                if img.get('data-src'):
                    img['src'] = urljoin(base_url, img['data-src'])
                    
            # Fix links
            for a in element.find_all('a'):
                if a.get('href'):
                    a['href'] = urljoin(base_url, a['href'])
                    
            # Fix other media elements
            for media in element.find_all(['video', 'source', 'iframe']):
                if media.get('src'):
                    media['src'] = urljoin(base_url, media['src'])
                if media.get('poster'):  # For video poster attribute
                    media['poster'] = urljoin(base_url, media['poster'])
        
        except Exception as e:
            if self.debug:
                logging.error(f"Error fixing links: {e}")

    def final_clean(self, element):
        """Perform final cleaning on the extracted content."""
        try:
            # Mark code blocks to preserve them
            self.common.mark_code_blocks(element)
    
            # Also mark instruction/prompt blocks
            self.common.preserve_instruction_blocks(element)
            
            # Remove empty paragraphs
            self._remove_empty_paragraphs(element)
            
            # Remove any remaining unlikely elements, but preserve code blocks
            self._remove_unlikely(element)
            
            # Remove empty divs, but preserve code blocks
            self._remove_empty_divs(element)
                    
            # Handle images
            self._handle_images(element)

            # Enhance code blocks with proper styling
            self._enhance_code_blocks(element)
    
            # Fix code blocks in instruction blocks
            self._fix_instruction_code_blocks(element)
            
            # Remove the preservation markers
            self.common.unmark_code_blocks(element)
                    
        except Exception as e:
            if self.debug:
                logging.error(f"Error in final_clean: {e}")

    def _handle_images(self, element):
        """Handle image-related tasks."""
        try:
            # Fix broken image tags (missing src)
            for img in element.find_all('img'):
                if not img.get('src') and img.get('data-src'):
                    img['src'] = img['data-src']
                elif not img.get('src') and img.get('data-original'):
                    img['src'] = img['data-original']
                # Remove images without a source
                if not img.get('src'):
                    img.decompose()

            # Add missing alt text for images
            for img in element.find_all('img'):
                if not img.get('alt'):
                    img['alt'] = 'Image'

            # Remove any inline styles from images
            for img in element.find_all('img'):
                if 'style' in img.attrs:
                    if self.debug:
                        logging.debug(f"Removing style attribute from img tag: {img}")
                    del img['style']

        except Exception as e:
            if self.debug:
                logging.error(f"Error handling images: {e}")
    
    def _enhance_code_blocks(self, element):
        """Add styling to code blocks to make them more readable."""
        try:
            # Style all code blocks
            for tag in element.find_all(attrs={'data-content-extractor-preserve': 'true'}):
                # Add classes for styling
                if 'class' not in tag.attrs:
                    tag['class'] = ['code-block']
                elif isinstance(tag['class'], list):
                    tag['class'].append('code-block')
                else:
                    tag['class'] = [tag['class'], 'code-block']
                    
                # Ensure code elements inside pre are preserved properly
                if tag.name == 'pre':
                    # Remove any existing inline styles that might conflict
                    if 'style' in tag.attrs:
                        del tag['style']
                    
                    # Add our own styling class
                    tag['class'] = tag.get('class', []) + ['content-extractor-pre']
                    
                    # Handle nested code tags
                    if tag.find('code'):
                        for code_tag in tag.find_all('code'):
                            if 'style' in code_tag.attrs:
                                del code_tag['style']
                            code_tag['class'] = code_tag.get('class', []) + ['content-extractor-code']
                
                # Handle standalone code tags
                elif tag.name == 'code':
                    if 'style' in tag.attrs:
                        del tag['style']
                    tag['class'] = tag.get('class', []) + ['content-extractor-code']
                    
                # For any other tags with code content
                else:
                    if 'style' in tag.attrs:
                        del tag['style']
                    tag['class'] = tag.get('class', []) + ['content-extractor-code-block']
                        
        except Exception as e:
            if self.debug:
                logging.error(f"Error in _enhance_code_blocks: {e}")

    def _remove_empty_paragraphs(self, element):
        # Remove empty paragraphs
        for p in element.find_all('p'):
            # Skip if it's a code block or contains code blocks
            if p.get('data-content-extractor-preserve'):
                continue
            if p.find(lambda t: t.get('data-content-extractor-preserve')):
                continue

            if not p.get_text(strip=True):
                p.decompose()

    def _remove_empty_divs(self, element):
        # Remove empty divs, but preserve code blocks
        for div in element.find_all('div'):
            # Skip if it's a code block or contains code blocks
            if div.get('data-content-extractor-preserve'):
                continue
            if div.find(lambda t: t.get('data-content-extractor-preserve')):
                continue

            if not div.get_text(strip=True) and len(div.find_all()) == 0:
                div.decompose()
    
    def _remove_unlikely(self, element):
        # Remove any remaining unlikely elements, but preserve code blocks
        for tag in element.find_all(True):  # Find all elements with any name
            try:
                # Skip if it's a code block or contains code blocks
                if tag.get('data-content-extractor-preserve'):
                    continue
                if tag.find(lambda t: t.get('data-content-extractor-preserve')):
                    continue

                # Safely check class and id attributes
                classes = tag.get('class', [])
                tag_id = tag.get('id', '')

                # Convert classes to string if it's a list
                class_str = ' '.join(classes) if isinstance(classes, list) else str(classes)
                id_str = str(tag_id) if tag_id else ''

                # Combine for pattern matching
                attr_str = f"{class_str} {id_str}".strip()

                if attr_str and any(pattern.search(attr_str) for pattern in self.negative_patterns):
                    if not any(pattern.search(attr_str) for pattern in self.code_patterns):
                        tag.decompose()
            except Exception as e:
                if self.debug:
                    logging.error(f"Error in final clean tag check: {e}")
                continue

    def preserve_code_whitespace(self, element):
        """Ensure whitespace is preserved in code blocks."""
        try:
            for pre in element.find_all('pre'):
                # Preserve the original whitespace
                if pre.string:
                    # If it's a direct text node
                    pre.string = pre.string
                else:
                    # For nested content, preserve structure
                    for code in pre.find_all('code'):
                        if code.string:
                            code.string = code.string
            
            # Handle standalone code blocks
            for code_block in element.find_all(class_=lambda c: c and 'code-block' in c):
                if code_block.string:
                    code_block.string = code_block.string
        except Exception as e:
            if self.debug:
                logging.error(f"Error preserving code whitespace: {e}")

    def fix_problematic_code_blocks(self, html_content):
        """Fix any problematic code blocks in the HTML content."""
        try:
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Find all pre and code elements
            for pre in soup.find_all('pre'):
                # Remove any nested pre tags (which can cause overlapping)
                for nested_pre in pre.find_all('pre'):
                    nested_pre.unwrap()  # Remove the tag but keep its contents
                    
                # Fix any code blocks with overlapping content
                if pre.find('code'):
                    code = pre.find('code')
                    # If there are multiple code blocks, merge them
                    if len(pre.find_all('code')) > 1:
                        # Get all the code content
                        code_contents = []
                        for c in pre.find_all('code'):
                            code_contents.append(c.get_text())
                            if c != pre.find('code'):  # Keep the first one, remove others
                                c.decompose()
                        # Set the content of the first code block
                        code.string = '\n'.join(code_contents)
                
                # Add proper classes
                pre['class'] = pre.get('class', []) + ['content-extractor-pre']
                
            # Wrap the modified HTML
            return str(soup)
        except Exception as e:
            if self.debug:
                logging.error(f"Error fixing problematic code blocks: {e}")
            return html_content  # Return original if there was an error

    def _fix_instruction_code_blocks(self, element):
        """Fix code blocks within instruction/prompt divs."""
        try:
            # Find all instruction blocks
            for instruction in element.find_all(attrs={'data-content-type': 'instruction'}):
                # Fix pre and code elements inside
                for pre in instruction.find_all('pre'):
                    # Make sure pre has proper classes
                    if 'class' not in pre.attrs:
                        pre['class'] = ['content-extractor-pre']
                    elif isinstance(pre['class'], list):
                        if 'content-extractor-pre' not in pre['class']:
                            pre['class'].append('content-extractor-pre')
                    else:
                        pre['class'] = [pre['class'], 'content-extractor-pre']
                    
                    # Fix code elements inside pre
                    for code in pre.find_all('code'):
                        # Preserve language class if it exists
                        lang_class = None
                        if 'class' in code.attrs:
                            classes = code['class'] if isinstance(code['class'], list) else [code['class']]
                            for cls in classes:
                                if cls.startswith('language-'):
                                    lang_class = cls
                                    break
                        
                        # Set proper classes
                        if lang_class:
                            code['class'] = ['content-extractor-code', lang_class]
                        else:
                            code['class'] = ['content-extractor-code']
                            
                        # Make sure the content is preserved exactly
                        if code.string:
                            code.string = code.string
        except Exception as e:
            if self.debug:
                logging.error(f"Error fixing instruction code blocks: {e}")


class MetadataExtractor:
    """Responsible for extracting metadata from HTML content."""
    
    def __init__(self, soup, url, debug=False):
        self.debug = debug
        self.soup = soup
        self.url = url
        
        # Patterns for finding dates in text
        self.date_patterns = [
            # ISO format: 2023-05-25
            re.compile(r'(\d{4}-\d{1,2}-\d{1,2})'),
            # Common US format: May 25, 2023
            re.compile(r'(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2},?\s+\d{4}', re.I),
            # Other common format: 25 May 2023
            re.compile(r'\d{1,2}\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{4}', re.I),
            # Numeric format: 05/25/2023
            re.compile(r'(\d{1,2}[/.-]\d{1,2}[/.-]\d{4})')
        ]
        
        # Patterns for finding author information
        self.author_patterns = [
            re.compile(r'author|byline|writer|penned by|written by|created by', re.I)
        ]
        
        # Patterns for finding tag information
        self.tag_patterns = [
            re.compile(r'tag|category|topic|keyword', re.I)
        ]
    
    def extract_metadata(self):
        """Extract metadata from the BeautifulSoup object."""
        try:
            metadata = {
                'title': self._extract_title(),
                'author': self._extract_author(),
                'published': self._extract_publish_date(),
                'tags': self._extract_tags(),
                'url': self.url,
                'description': self._extract_description(),
                'image': self._extract_main_image(),
                'site_name': self._extract_site_name()
            }
            print(metadata['author'])
            
            return metadata
        except Exception as e:
            if self.debug:
                logging.error(f"Error in extract_metadata: {e}")
                logging.error(traceback.format_exc())
            return {
                'title': 'Unknown',
                'author': 'Unknown',
                'date': None,
                'tags': [],
                'url': self.url,
                'description': '',
                'image': '',
                'site_name': self._extract_domain()
            }
    
    def _extract_title(self):
        """Extract the title of the article."""
        try:
            # Try to find the most relevant title
            
            # First check for OpenGraph title
            og_title = self.soup.find('meta', property='og:title')
            if og_title and og_title.get('content'):
                return og_title.get('content').strip()
                
            # Then check for article/h1 in main content
            article = self.soup.find('article')
            if article and article.find('h1'):
                return article.find('h1').get_text(strip=True)
            
            # Then check for any h1
            h1 = self.soup.find('h1')
            if h1:
                return h1.get_text(strip=True)
            
            # Fall back to the title tag
            title_tag = self.soup.title
            if title_tag:
                title_text = title_tag.get_text(strip=True)
                # Remove site name from title if present
                site_name = self._extract_site_name(self.soup, '')
                if site_name and site_name in title_text:
                    title_text = title_text.replace(f" - {site_name}", "")
                    title_text = title_text.replace(f" | {site_name}", "")
                return title_text
        except Exception as e:
            if self.debug:
                logging.error(f"Error in _extract_title: {e}")
        
        return "Untitled Article"
    
    def _extract_author(self):
        """Extract the author of the article."""
        try:
            # Try meta tags first
            for meta in self.soup.find_all('meta'):
                prop = meta.get('property', '')
                name = meta.get('name', '')
                if 'author' in prop.lower() or 'author' in name.lower():
                    if meta.get('content'):
                        return meta.get('content').strip()
            
            # Look for schema.org metadata
            author_schema = self.soup.find('span', itemprop='author')
            if author_schema:
                name_tag = author_schema.find('span', itemprop='name')
                if name_tag:
                    return name_tag.get_text(strip=True)
            
            # Look for common author class/id patterns
            for pattern in self.author_patterns:
                # Check for elements with matching class or id
                for attr in ['class', 'id']:
                    for element in self.soup.find_all(attrs={attr: pattern}):
                        author_text = element.get_text(strip=True)
                        # Clean up common prefixes
                        for prefix in ['by ', 'author: ', 'written by ', 'posted by ']:
                            if author_text.lower().startswith(prefix):
                                author_text = author_text[len(prefix):].strip()
                        if author_text and len(author_text) < 100:  # Avoid long text that's probably not an author
                            return author_text
            
            # Look for byline class
            byline = self.soup.find(class_='byline')
            if byline:
                return byline.get_text(strip=True)
                
            # Look for author links
            author_link = self.soup.find('a', rel='author')
            if author_link:
                return author_link.get_text(strip=True)
                
        except Exception as e:
            if self.debug:
                logging.error(f"Error in _extract_author: {e}")
        
        return "Unknown Author"
    
    def _extract_publish_date(self):
        """Extract the publication date of the article."""
        try:
            # Try meta tags first
            for meta in self.soup.find_all('meta'):
                prop = meta.get('property', '')
                name = meta.get('name', '')
                if any(date_term in prop.lower() or date_term in name.lower() 
                       for date_term in ['published_time', 'publication_date', 'date', 'release_date']):
                    if meta.get('content'):
                        return meta.get('content').strip()
            
            # Look for time tags
            time_tag = self.soup.find('time')
            if time_tag:
                datetime_attr = time_tag.get('datetime')
                if datetime_attr:
                    return datetime_attr
                return time_tag.get_text(strip=True)
            
            # Look for schema.org metadata
            date_schema = self.soup.find(['span', 'meta'], itemprop='datePublished')
            if date_schema:
                if date_schema.get('content'):
                    return date_schema.get('content')
                return date_schema.get_text(strip=True)
            
            # Look for elements with date-related classes
            date_classes = ['date', 'published', 'timestamp', 'time', 'article-date']
            for date_class in date_classes:
                date_element = self.soup.find(class_=lambda c: c and date_class in c.lower())
                if date_element:
                    date_text = date_element.get_text(strip=True)
                    # Try to extract a date-like pattern
                    for pattern in self.date_patterns:
                        match = pattern.search(date_text)
                        if match:
                            return match.group(0)
                    return date_text
                    
        except Exception as e:
            if self.debug:
                logging.error(f"Error in _extract_date: {e}")
        
        return None
    
    def _extract_tags(self):
        """Extract article tags or categories."""
        tags = []
        try:
            # Look for meta keywords
            keywords_meta = self.soup.find('meta', attrs={'name': 'keywords'})
            if keywords_meta and keywords_meta.get('content'):
                keywords = keywords_meta.get('content').split(',')
                tags.extend([k.strip() for k in keywords if k.strip()])
            
            # Look for tag links
            for pattern in self.tag_patterns:
                # Check for elements with matching class or id
                for attr in ['class', 'id']:
                    for element in self.soup.find_all(attrs={attr: pattern}):
                        # Look for links inside the tag container
                        for link in element.find_all('a'):
                            tag_text = link.get_text(strip=True)
                            if tag_text and tag_text not in tags and len(tag_text) < 50:
                                tags.append(tag_text)
            
            # Look for article tags with common classes
            tag_classes = ['tag', 'category', 'topic', 'article-tag']
            for tag_class in tag_classes:
                for tag_element in self.soup.find_all(class_=lambda c: c and tag_class in c.lower()):
                    tag_text = tag_element.get_text(strip=True)
                    if tag_text and tag_text not in tags and len(tag_text) < 50:
                        tags.append(tag_text)
                        
        except Exception as e:
            if self.debug:
                logging.error(f"Error in _extract_tags: {e}")
        
        return tags
    
    def _extract_description(self):
        """Extract the article description or summary."""
        try:
            # Try meta description first
            meta_desc = self.soup.find('meta', attrs={'name': 'description'})
            if meta_desc and meta_desc.get('content'):
                return meta_desc.get('content').strip()
            
            # Try OpenGraph description
            og_desc = self.soup.find('meta', property='og:description')
            if og_desc and og_desc.get('content'):
                return og_desc.get('content').strip()
            
            # Look for article summary or intro paragraph
            summary_classes = ['summary', 'article-summary', 'intro', 'article-intro', 'description', 'excerpt']
            for summary_class in summary_classes:
                summary = self.soup.find(class_=lambda c: c and summary_class in c.lower())
                if summary:
                    return summary.get_text(strip=True)
            
            # Fall back to first paragraph
            first_p = self.soup.find('p')
            if first_p:
                text = first_p.get_text(strip=True)
                if len(text) > 20:  # Ensure it's a substantial paragraph
                    return text
                    
        except Exception as e:
            if self.debug:
                logging.error(f"Error in _extract_description: {e}")
        
        return ""
    
    def _extract_main_image(self):
        """Extract the main image URL of the article."""
        try:
            # Try OpenGraph image
            og_image = self.soup.find('meta', property='og:image')
            if og_image and og_image.get('content'):
                return urljoin(self.url, og_image.get('content'))
            
            # Try Twitter image
            twitter_image = self.soup.find('meta', attrs={'name': 'twitter:image'})
            if twitter_image and twitter_image.get('content'):
                return urljoin(self.url, twitter_image.get('content'))
            
            # Look for schema.org image
            schema_image = self.soup.find('link', itemprop='image')
            if schema_image and schema_image.get('href'):
                return urljoin(self.url, schema_image.get('href'))
            
            # Look for article image with common classes
            image_classes = ['featured-image', 'article-image', 'post-image', 'entry-image']
            for image_class in image_classes:
                image = self.soup.find(class_=lambda c: c and image_class in c.lower())
                if image:
                    img_tag = image.find('img')
                    if img_tag and img_tag.get('src'):
                        return urljoin(self.url, img_tag.get('src'))
            
            # Fall back to first substantial image
            for img in self.soup.find_all('img'):
                if img.get('src') and not img.get('src').endswith(('.gif', '.svg')):
                    # Skip small icons
                    width = img.get('width')
                    height = img.get('height')
                    if width and height:
                        try:
                            if int(width) < 100 or int(height) < 100:
                                continue
                        except ValueError:
                            pass
                    return urljoin(self.url, img.get('src'))
                    
        except Exception as e:
            if self.debug:
                logging.error(f"Error in _extract_main_image: {e}")
        
        return ""
    
    def _extract_site_name(self):
        """Extract the site name."""
        try:
            # Try OpenGraph site name
            og_site = self.soup.find('meta', property='og:site_name')
            if og_site and og_site.get('content'):
                return og_site.get('content').strip()
            
            # Try application name
            app_name = self.soup.find('meta', attrs={'name': 'application-name'})
            if app_name and app_name.get('content'):
                return app_name.get('content').strip()
            
            # Look for site logo/brand
            for brand in self.soup.find_all(class_=lambda c: c and 'brand' in c.lower()):
                brand_text = brand.get_text(strip=True)
                if brand_text:
                    return brand_text
            
            # Fall back to domain name
            if self.url:
                return self._extract_domain(self.url)
                
        except Exception as e:
            if self.debug:
                logging.error(f"Error in _extract_site_name: {e}")
        
        return self._extract_domain() if self.url else "Unknown Site"
    
    def _extract_domain(self):
        """Extract domain name from URL."""
        try:
            from urllib.parse import urlparse
            domain = urlparse(self.url).netloc
            # Remove www. if present
            if domain.startswith('www.'):
                domain = domain[4:]
            return domain
        except Exception:
            return "Unknown Domain"


# Example usage
def test_extractor():
    url = "https://lilianweng.github.io/posts/2023-06-23-agent/"
    # url = "https://breakingdefense.com/2025/05/how-a-key-pentagon-tech-leader-plans-on-blowing-up-outdated-software-risk-framework/"
    try:
        extractor = ContentExtractor(debug=True)
        result = extractor.extract(url)
        print(f"Title: {result['title']}")
        print(f"Content length: {len(result['content'])}")
        
        to_html(result)
        
    except Exception as e:
        print(f"Error: {e}")

def to_html(result):
    # Save to file for inspection
    with open(f'extracted_content_{VERSION}.html', 'w', encoding='utf-8') as f:
        f.write(f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>{result['title']}</title>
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
            <h1>{result['title']}</h1>
            <div class="source">Source: <a href="{result['url']}">{result['url']}</a></div>
            {result['content']}
        </body>
        </html>
        """)
    print("Content saved to extracted_content.html")

def test_metadata():
    from downloader import standard_dl
    
    url = "https://lilianweng.github.io/posts/2023-06-23-agent/"
    try:
        page_content = standard_dl(url)
        soup = BeautifulSoup(page_content, 'html.parser')
        
        # Test direct HTML inspection
        print("Title:", soup.find('title').get_text() if soup.find('title') else "None")
        print("Meta description:", soup.find('meta', attrs={'name': 'description'}).get('content') if soup.find('meta', attrs={'name': 'description'}) else "None")
        
        # Test the extractor
        metadata = MetadataExtractor(soup, url, debug=True).extract_metadata()
        print(f"Extracted title: {metadata['title']}")
        print(f"Extracted author: {metadata['author']}")
        print(f"Extracted description: {metadata['description']}")
        print(f"Extracted published date: {metadata['published']}")
        print(f"Extracted tags: {metadata['tags']}")
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_extractor()
    # test_metadata()