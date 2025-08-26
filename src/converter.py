""" converter.py (Orchestrator):

    Responsibility: The main function that ties everything together. It calls the downloader, parser, image downloader, and markdown converter in the correct sequence.
    
    Why: Provides a clear entry point for the conversion process. Keeps the cli.py clean and focused on handling command-line arguments.
"""

import downloader
import content_extractor
# from . import image_downloader
import io_utils
import markdown_converter



def convert_url(url, output_dir):
    """Converts a web page to Markdown and saves it to a file."""

    # 1. Download the page
    html_content = downloader.download_page(url)
    if not html_content:
        return  # Stop if download failed

    # print(html_content)
    # Store For Reuse
    # io_utils.save_file('html_content.txt', html_content)
    # io_utils.save_pickle(html_content, 'html_content')
    # html_content = io_utils.open_pickle('html_content.pickle')

    # 2. Parse the HTML
    data = content_extractor.ContentExtractor(False).extract(html_content, url)

    
    # Store For Reuse
    # io_utils.save_pickle(data, 'soup_data')

    # 3. Manage downloading images


    # 4. Convert to Markdown
    markdown = markdown_converter.create_markdown(data) #Image paths are relative to the image directory

    # print(output_dir)
    # 5. Save the Markdown to a file
    filepath = io_utils.save_markdown(data, markdown, output_dir)
    print(f"Successfully converted {url} to {filepath}")






    # REMOVED #TODO
    # # 3. Create a directory for images (relative to the output Markdown file)
    # image_dir = os.path.join(output_dir, "images")  # Subdirectory for images
    # os.makedirs(image_dir, exist_ok=True)

    # # 4. Download the images and update their paths in the data
    # downloaded_image_paths = []
    # for image_url in data['images']:
    #     filepath = image_downloader.download_image(image_url, image_dir, url)
    #     if filepath:
    #         downloaded_image_paths.append(os.path.basename(filepath)) #Just store the filename
    #     else:
    #         downloaded_image_paths.append(image_url) #Keep original URL if download fails

    # data['images'] = downloaded_image_paths # Update the image list with local paths