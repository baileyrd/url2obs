from datetime import datetime
from bs4 import BeautifulSoup
import re
from collections import defaultdict
import math
import logging
import traceback
from urllib.parse import urljoin


VERSION = '07'

class ContentExtractor:
    """Custom implementation of a content extraction algorithm."""

    def __init__(self, debug=False):
        self.debug = debug
        if debug:
            logging.basicConfig(level=logging.DEBUG)

        self.pattern_manager = PatternManager()
        self.cleaner = HtmlCleaner(self.pattern_manager, debug)
        self.scorer = ContentScorer(debug)
        self.formatter = ContentFormatter(debug, self.pattern_manager)  # Pass pattern_manager
        self.debug = debug # make sure the debug is accessible to the content extractor

    def extract(self, html_content, url):
        """Extract the main content from a URL."""
        try:
            return self._extract_from_html(html_content, url)
        except Exception as e:
            if self.debug:
                logging.error(f"Error in extract: {e}")
                logging.error(traceback.format_exc())
            return {
                'title': 'Error',
                'content': f"<div class='error'>Failed to extract content: {str(e)}</div>",
                'url': url
            }

    def _extract_from_html(self, html, url):
        """Extract the main content from HTML."""
        try:
            self.soup = BeautifulSoup(html, 'html.parser')

            metadata = MetadataExtractor(self.soup)

            # Remove unwanted elements
            self.cleaner.clean_page(self.soup)

            # Find all paragraphs
            paragraphs = self.soup.find_all('p')

            # Score all potential parent elements
            candidates = self.scorer._score_paragraphs(paragraphs, self.pattern_manager)

            # Find the best candidate
            top_candidate = self.scorer._select_best_candidate(candidates)

            # Extract the article content
            article_content = self.formatter._extract_article_content(self, content_extractor=self, top_candidate=top_candidate, candidates=candidates, url=url)

            # Prepare front matter
            front_matter = (
                '---\n'
                f'category: "[[Clippings]]"\n'
                f'author: {metadata.author}\n'
                f'title: {metadata.title}\n'
                f'description: {metadata.description}\n'
                f'source: {url}\n'
                f'clipped: {datetime.now().strftime("%Y-%m-%d")}\n'
                f'published: {metadata.published}\n'
                f'tags: {metadata.tags}\n'
                '---\n'
            )

            # Return in the expected format
            return {
                'title': metadata.title,
                'content': article_content,
                'url': url,
                'front_matter': front_matter,
                'full_content': front_matter + article_content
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

    def _final_clean(self, element):
        """Perform final cleaning on the extracted content."""
        try:
            # Mark code blocks to preserve them
            self._mark_code_blocks(element)

            # Also mark instruction/prompt blocks
            self._preserve_instruction_blocks(element)

            # Remove empty paragraphs
            for p in element.find_all('p'):
                # Skip if it's a code block or contains code blocks
                if p.get('data-content-extractor-preserve'):
                    continue
                if p.find(lambda t: t.get('data-content-extractor-preserve')):
                    continue

                if not p.get_text(strip=True):
                    p.decompose()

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

                    if attr_str and any(pattern.search(attr_str) for pattern in self.pattern_manager.negative_patterns):
                        if not any(pattern.search(attr_str) for pattern in self.pattern_manager.code_patterns):
                            tag.decompose()
                except Exception as e:
                    if self.debug:
                        logging.error(f"Error in final clean tag check: {e}")
                    continue

            # Remove empty divs, but preserve code blocks
            for div in element.find_all('div'):
                # Skip if it's a code block or contains code blocks
                if div.get('data-content-extractor-preserve'):
                    continue
                if div.find(lambda t: t.get('data-content-extractor-preserve')):
                    continue

                if not div.get_text(strip=True) and len(div.find_all()) == 0:
                    div.decompose()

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

            # Enhance code blocks with proper styling
            self._enhance_code_blocks(element)

            # Fix code blocks in instruction blocks
            self._fix_instruction_code_blocks(element)

            # Remove the preservation markers
            self._unmark_code_blocks(element)

        except Exception as e:
            if self.debug:
                logging.error(f"Error in _final_clean: {e}")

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

    def _preserve_code_whitespace(self, element):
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

    def _fix_problematic_code_blocks(self, html_content):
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

    def _mark_code_blocks(self, soup):
        """Mark code blocks to preserve them during cleaning."""
        try:
            # Mark by tag name
            for tag_name in self.pattern_manager.preserve_tags:
                for tag in soup.find_all(tag_name):
                    tag['data-content-extractor-preserve'] = 'true'

            # Mark by class or id
            for tag in soup.find_all(True):
                classes = tag.get('class', [])
                tag_id = tag.get('id', '')

                class_str = ' '.join(classes) if isinstance(classes, list) else str(classes)
                id_str = str(tag_id) if tag_id else ''

                attr_str = f"{class_str} {id_str}".strip()

                if attr_str and any(pattern.search(attr_str) for pattern in self.pattern_manager.code_patterns):
                    tag['data-content-extractor-preserve'] = 'true'

        except Exception as e:
            if self.debug:
                logging.error(f"Error in _mark_code_blocks: {e}")

    def _unmark_code_blocks(self, soup):
        """Remove the preservation markers."""
        try:
            for tag in soup.find_all(attrs={'data-content-extractor-preserve': 'true'}):
                del tag['data-content-extractor-preserve']
        except Exception as e:
            if self.debug:
                logging.error(f"Error in _unmark_code_blocks: {e}")

    def _preserve_instruction_blocks(self, soup):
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

            for div in soup.find_all(['div', 'section']):
                classes = div.get('class', [])
                if isinstance(classes, list):
                    class_str = ' '.join(classes)
                else:
                    class_str = str(classes)

                if any(pattern.search(class_str) for pattern in self.pattern_manager.instruction_patterns):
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
    def __init__(self, soup):
        self.soup = soup

    def _get_meta_content(self, attr, value):
        """Get meta content by name or property"""
        element = self.soup.select_one(f"meta[{attr}='{value}']")
        return element.get("content", "").strip() if element else ""

    @property
    def author(self):
        # Extract author information
        author = self._get_meta_content("name", "author") or \
                 self._get_meta_content("property", "author") or \
                 self._get_meta_content("property", "og:site_name")

        return f"[[{author}]]" if author else ""

    @property
    def title(self):
        title_tag = self.soup.find('title')
        return title_tag.get_text() if title_tag else ""

    @property
    def published(self):
        try:
            # Try multiple common meta tags for dates
            for prop in ['article:published_time', 'og:published_time', 'datePublished']:
                meta_date = self.soup.find('meta', property=prop) or self.soup.find('meta', itemprop=prop)
                if meta_date and meta_date.get('content'):
                    date_str = meta_date.get('content')
                    date_obj = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                    return date_obj.strftime("%Y-%m-%d")

            # Look for time elements
            time_el = self.soup.find('time')
            if time_el and time_el.get('datetime'):
                date_str = time_el.get('datetime')
                date_obj = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                return date_obj.strftime("%Y-%m-%d")

            return None
        except Exception as e:
            print(f"Error extracting publish date: {e}")
            return None

    @property
    def tags(self):
        tags = ''
        keywords_meta = self.soup.select_one('meta[name="keywords" i]')
        if keywords_meta:
            keywords = keywords_meta.get('content', '').split(',')
            for keyword in keywords:
                tag = ' ' + ''.join(keyword.strip())
                tags += tag
        return tags

    @property
    def description(self):
        desc_meta = self.soup.find('meta', attrs={'name': 'description'})
        return desc_meta['content'] if desc_meta else None


class PatternManager:
    """Manages patterns used for content extraction."""

    def __init__(self):
        self.negative_patterns = [
            re.compile(r'comment|meta|footer|footnote|foot|header|menu|sidebar|navigation|nav|banner|ad-', re.I),
            re.compile(r'combx|disqus|comment|community|share|extra|rss|shoutbox|sponsor', re.I),
            re.compile(r'hidden|social|widget|related|recommended|popular', re.I)
        ]

        self.positive_patterns = [
            re.compile(r'article|body|content|entry|main|page|post|text|blog|story', re.I),
            re.compile(r'column|main|shadow', re.I)
        ]

        self.code_patterns = [
            re.compile(r'code|pre|syntax|highlight|snippet|gist|codeblock', re.I)
        ]

        self.instruction_patterns = [
            re.compile(r'instruction|prompt|exercise|tutorial|task|assignment', re.I)
        ]

        self.unlikely_tags = {'aside', 'footer', 'nav', 'menu', 'style', 'script', 'head', 'iframe', 'noscript'}
        self.preserve_tags = {'pre', 'code'}


class HtmlCleaner:
    """Handles cleaning of HTML content."""

    def __init__(self, pattern_manager, debug=False):
        self.pattern_manager = pattern_manager
        self.debug = debug
        self.unlikely_tags = pattern_manager.unlikely_tags
        self.preserve_tags = pattern_manager.preserve_tags
        self.negative_patterns = pattern_manager.negative_patterns
        self.positive_patterns = pattern_manager.positive_patterns
        self.code_patterns = pattern_manager.code_patterns
        self.instruction_patterns = pattern_manager.instruction_patterns

    def clean_page(self, soup):
        """Remove unwanted elements from the page but preserve code blocks."""
        try:
            # First, mark code blocks to preserve them
            self._mark_code_blocks(soup)

            # Also mark instruction/prompt blocks
            self._preserve_instruction_blocks(soup)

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
            self._unmark_code_blocks(soup)
        except Exception as e:
            if self.debug:
                logging.error(f"Error in clean_page: {e}")

    def _mark_code_blocks(self, soup):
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

    def _unmark_code_blocks(self, soup):
        """Remove the preservation markers."""
        try:
            for tag in soup.find_all(attrs={'data-content-extractor-preserve': 'true'}):
                del tag['data-content-extractor-preserve']
        except Exception as e:
            if self.debug:
                logging.error(f"Error in _unmark_code_blocks: {e}")

    def _preserve_instruction_blocks(self, soup):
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

            for div in soup.find_all(['div', 'section']):
                classes = div.get('class', [])
                if isinstance(classes, list):
                    class_str = ' '.join(classes)
                else:
                    class_str = str(classes)

                if any(pattern.search(class_str) for pattern in self.instruction_patterns):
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


class ContentScorer:
    """Scores content to identify the main article."""

    def __init__(self, debug=False):
        self.debug = debug

    def _score_paragraphs(self, paragraphs, pattern_manager):
        """Score paragraphs and their parent elements."""
        candidates = defaultdict(lambda: {'score': 0, 'element': None})
        unlikely_tags = pattern_manager.unlikely_tags
        positive_patterns = pattern_manager.positive_patterns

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
                        if parent.name in unlikely_tags:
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

                            if attr_str and any(pattern.search(attr_str) for pattern in positive_patterns):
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
                logging.error(f"Error in _score_paragraphs: {e}")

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

    def _select_best_candidate(self, candidates):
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
                logging.error(f"Error in _select_best_candidate: {e}")
            return {'element': None, 'score': 0}


class ContentFormatter:
    """Formats extracted content for output."""

    def __init__(self, debug=False, pattern_manager=None):  # Added pattern_manager
        self.debug = debug
        self.pattern_manager = pattern_manager # Capture the pattern manager

    def _extract_article_content(self, content_extractor, top_candidate, candidates, url):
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
                        self._fix_links(content_extractor, copied_element, url)
                        article_div.append(copied_element)
                    else:
                        # Fallback: convert to string and parse back
                        element_html = str(element)
                        parsed_element = BeautifulSoup(element_html, 'html.parser')
                        # Fix image links
                        self._fix_links(content_extractor, parsed_element, url)
                        article_div.append(parsed_element)
                except Exception as e:
                    if self.debug:
                        logging.error(f"Error appending element: {e}")
                    # Another fallback approach
                    try:
                        element_html = str(element)
                        temp_soup = BeautifulSoup(element_html, 'html.parser')
                        # Fix image links
                        self._fix_links(content_extractor, temp_soup, url)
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
                            if sibling.name in content_extractor.pattern_manager.unlikely_tags:
                                continue

                            # Check if it's a good candidate
                            sibling_id = id(sibling)
                            if sibling_id in candidates and candidates[sibling_id]['score'] >= threshold:
                                if hasattr(sibling, 'copy') and callable(sibling.copy):
                                    copied_sibling = sibling.copy()
                                    # Fix image links
                                    self._fix_links(content_extractor, copied_sibling, url)
                                    article_div.append(copied_sibling)
                                else:
                                    # Fallback method
                                    sibling_html = str(sibling)
                                    parsed_sibling = BeautifulSoup(sibling_html, 'html.parser')
                                    # Fix image links
                                    self._fix_links(content_extractor, parsed_sibling, url)
                                    article_div.append(parsed_sibling)
                        except Exception as e:
                            if self.debug:
                                logging.error(f"Error adding sibling: {e}")

        except Exception as e:
            if self.debug:
                logging.error(f"Error in _extract_article_content: {e}")
            article_div.append(BeautifulSoup(f'<p>Error extracting content: {e}</p>', 'html.parser').p)

        # Clean up the final content
        content_extractor._final_clean(article_div)

        # Ensure code blocks have preserved whitespace
        content_extractor._preserve_code_whitespace(article_div)

        # Get the HTML content
        html_content = str(article_div)

        # Fix any problematic code blocks
        fixed_html = content_extractor._fix_problematic_code_blocks(html_content)

        return fixed_html

    def _fix_links(self, content_extractor, element, base_url):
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


def test_extractor():
    from downloader import alt_downloader

    url = "https://lilianweng.github.io/posts/2023-06-23-agent/"
    try:
        page_content = alt_downloader(url)
        extractor = ContentExtractor(debug=True)
        result = extractor.extract(page_content, url)
        print(f"Title: {result['title']}")
        print(f"Content length: {len(result['content'])}")

        # Print the front matter separately
        print("Front Matter:")
        print(result['front_matter'])

        # to_html(result)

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
            <pre class="front-matter">{result['front_matter']}</pre>
            <hr>
            {result['content']}
        </body>
        </html>
        """)
    print("Content saved to extracted_content.html")


if __name__ == "__main__":
    test_extractor()
