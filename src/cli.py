""" cli.py or main.py (Command-Line Interface):

    Responsibility: Handles user interaction, command-line argument parsing (using argparse or click), and orchestrates the overall process.

    Why: This is the entry point for your application. Makes it easy to run your application from the command line 
    (e.g., python cli.py --url https://example.com --output-dir notes).
"""


import argparse
import sys
import converter  # Assuming your main logic is in converter.py

def main():
    parser = argparse.ArgumentParser(description="Convert web pages to Obsidian-friendly markdown.")
    parser.add_argument("--url", help="URL of the web page to convert")
    parser.add_argument("--urls", help="Path to a file containing a list of URLs (one per line)")
    parser.add_argument("--output_dir", default="Clippings", help="Directory to store the markdown files")

    # For testing purposes
    # sys.argv = ['cli.py', '--url', 'https://breakingdefense.com/2025/05/how-a-key-pentagon-tech-leader-plans-on-blowing-up-outdated-software-risk-framework/', '--output_dir', 'test']
    # sys.argv = ['cli.py', '--url', 'https://lilianweng.github.io/posts/2023-06-23-agent/']
    sys.argv = ['cli.py', '--url', 'https://riskonnect.com/customer-success-stories/us-army-active-risk-manager/']

    args = parser.parse_args()

    if args.url:
        converter.convert_url(args.url, args.output_dir)
    elif args.urls:
        with open(args.urls, 'r') as f:
            urls = [line.strip() for line in f]
        for url in urls:
            converter.convert_url(url, args.output_dir)
    else:
        print("Please provide a URL or a file containing URLs.")

if __name__ == "__main__":
    main()
