""" cli.py or main.py (Command-Line Interface):

    Responsibility: Handles user interaction, command-line argument parsing (using argparse or click), and orchestrates the overall process.

    Why: This is the entry point for your application. Makes it easy to run your application from the command line 
    (e.g., python cli.py --url https://example.com --output-dir notes).
"""


import argparse
import converter  # Assuming your main logic is in converter.py

def read_url_file(path: str) -> list[str]:
    """Return the URLs in a file, skipping blank lines and # comments."""
    with open(path, 'r', encoding='utf-8-sig') as f:
        lines = [line.strip() for line in f]
    return [line for line in lines if line and not line.startswith('#')]

def main():
    parser = argparse.ArgumentParser(description="Convert web pages to Obsidian-friendly markdown.")
    parser.add_argument("--url", help="URL of the web page to convert")
    parser.add_argument("--urls", help="Path to a file containing a list of URLs (one per line)")
    parser.add_argument("--output_dir", default="Clippings", help="Directory to store the markdown files")

    args = parser.parse_args()

    if args.url:
        converter.convert_url(args.url, args.output_dir)
    elif args.urls:
        for url in read_url_file(args.urls):
            converter.convert_url(url, args.output_dir)
    else:
        print("Please provide a URL or a file containing URLs.")

if __name__ == "__main__":
    main()
