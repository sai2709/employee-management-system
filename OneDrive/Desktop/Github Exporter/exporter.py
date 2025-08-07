import os
import requests
import pandas as pd
import csv
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
import time
import json
import re
import hashlib
from pathlib import Path

# Load environment variables if .env file exists
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

class GitHubIssuesExporter:
    """
    Enhanced GitHub Issues Exporter for grant tracking and budget reporting.
    
    This class exports GitHub issues with comprehensive data for tracking work
    completed by volunteers and contractors. Designed for portability across
    cloud platforms (GCP, AWS, Google Workspace, Salesforce Data Cloud).
    """
    
    def __init__(self, token: Optional[str], owner: str, repo: str, 
                 output_dir: str = "github_exports", max_file_size_mb: int = 50):
        """
        Initialize the GitHub Issues Exporter
        
        Args:
            token: GitHub personal access token (optional for public repos)
            owner: Repository owner/organization name
            repo: Repository name
            output_dir: Directory for output files
            max_file_size_mb: Maximum file size before creating new file
        """
        self.token = token
        self.owner = owner
        self.repo = repo
        self.output_dir = Path(output_dir)
        self.max_file_size_bytes = max_file_size_mb * 1024 * 1024
        self.base_url = "https://api.github.com"
        
        # Create output directory if it doesn't exist
        self.output_dir.mkdir(exist_ok=True)
        
        # Setup HTTP session with headers
        self.session = requests.Session()
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "GitHub-Issues-Exporter/1.0"
        }
        if token:
            headers["Authorization"] = f"token {token}"
        self.session.headers.update(headers)
    
    def generate_unique_id(self, issue: Dict[str, Any]) -> str:
        """
        Generate a unique, stable ID for tracking issue lifecycle
        
        Args:
            issue: Raw issue data from GitHub API
            
        Returns:
            Unique identifier string
        """
        # Use repository info + issue number for stable ID
        base_string = f"{self.owner}/{self.repo}/issues/{issue.get('number', '')}"
        return hashlib.md5(base_string.encode()).hexdigest()[:12]
    
    def extract_datetime_components(self, datetime_str: Optional[str]) -> Dict[str, str]:
        """
        Split datetime string into separate date and time components
        
        Args:
            datetime_str: ISO format datetime string from GitHub API
            
        Returns:
            Dictionary with date, time, and timezone components
        """
        if not datetime_str:
            return {
                'date': '',
                'time': '',
                'timezone': '',
                'timestamp': ''
            }
        
        try:
            # Parse ISO format datetime
            dt = datetime.fromisoformat(datetime_str.replace('Z', '+00:00'))
            
            return {
                'date': dt.strftime('%Y-%m-%d'),
                'time': dt.strftime('%H:%M:%S'),
                'timezone': dt.strftime('%z'),
                'timestamp': datetime_str  # Keep original for reference
            }
        except (ValueError, AttributeError):
            return {
                'date': '',
                'time': '',
                'timezone': '',
                'timestamp': datetime_str
            }
    
    def extract_image_links(self, text: Optional[str]) -> List[str]:
        """
        Extract image URLs from issue body or comments
        
        Args:
            text: Text content to search for images
            
        Returns:
            List of image URLs found
        """
        if not text:
            return []
        
        # Regex patterns for different image formats
        patterns = [
            r'!\[.*?\]\((https?://[^\s\)]+\.(png|jpg|jpeg|gif|svg|webp))\)',  # Markdown images
            r'<img[^>]+src=["\']([^"\']+)["\'][^>]*>',  # HTML img tags
            r'(https?://[^\s]+\.(png|jpg|jpeg|gif|svg|webp))',  # Direct image URLs
        ]
        
        images = []
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                # Handle different regex group structures
                for match in matches:
                    if isinstance(match, tuple):
                        images.append(match[0])
                    else:
                        images.append(match)
        
        return list(set(images))  # Remove duplicates
    
    def get_all_issues(self, state: str = "all") -> List[Dict[str, Any]]:
        """
        Fetch all issues from the repository with comprehensive data
        
        Args:
            state: Issue state - 'open', 'closed', or 'all'
            
        Returns:
            List of issue dictionaries with full data
        """
        issues = []
        page = 1
        per_page = 100
        
        print(f"Fetching issues from {self.owner}/{self.repo}...")
        
        while True:
            url = f"{self.base_url}/repos/{self.owner}/{self.repo}/issues"
            params = {
                "state": state,
                "page": page,
                "per_page": per_page,
                "sort": "created",
                "direction": "desc"
            }
            
            try:
                response = self.session.get(url, params=params)
                response.raise_for_status()
                
                page_issues = response.json()
                
                if not page_issues:
                    break
                
                # Filter out pull requests (GitHub API includes PRs in issues endpoint)
                actual_issues = [issue for issue in page_issues if 'pull_request' not in issue]
                issues.extend(actual_issues)
                
                print(f"Fetched page {page}, found {len(actual_issues)} issues")
                page += 1
                
                # Rate limiting - GitHub allows 5000 requests per hour for authenticated requests
                time.sleep(0.1)
                
            except requests.exceptions.RequestException as e:
                print(f"Error fetching issues: {e}")
                break
        
        print(f"Total issues fetched: {len(issues)}")
        return issues
    
    def get_issue_comments(self, issue_number: int) -> List[Dict[str, Any]]:
        """
        Fetch comments for a specific issue
        
        Args:
            issue_number: Issue number
            
        Returns:
            List of comment dictionaries
        """
        url = f"{self.base_url}/repos/{self.owner}/{self.repo}/issues/{issue_number}/comments"
        
        try:
            response = self.session.get(url)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Error fetching comments for issue {issue_number}: {e}")
            return []
    
    def process_issue_data(self, issues: List[Dict[str, Any]], 
                          include_comments: bool = True) -> List[Dict[str, Any]]:
        """
        Process raw issue data into comprehensive format for grant tracking
        
        Args:
            issues: List of raw issue dictionaries from GitHub API
            include_comments: Whether to fetch and include comment data
            
        Returns:
            List of processed issue dictionaries with all available fields
        """
        processed_issues = []
        
        for i, issue in enumerate(issues):
            print(f"Processing issue {i+1}/{len(issues)}: #{issue.get('number', 'Unknown')}")
            
            # Generate unique tracking ID
            unique_id = self.generate_unique_id(issue)
            
            # Extract datetime components
            created_dt = self.extract_datetime_components(issue.get('created_at'))
            updated_dt = self.extract_datetime_components(issue.get('updated_at'))
            closed_dt = self.extract_datetime_components(issue.get('closed_at'))
            
            # Extract labels with detailed information
            labels = issue.get('labels', [])
            label_names = [label['name'] for label in labels]
            label_colors = [label['color'] for label in labels]
            label_descriptions = [label.get('description', '') for label in labels]
            
            # Extract assignees and requestors
            assignees = issue.get('assignees', [])
            assignee_logins = [assignee['login'] for assignee in assignees]
            assignee_types = [assignee.get('type', 'User') for assignee in assignees]
            
            # Extract milestone information
            milestone = issue.get('milestone', {})
            milestone_data = {}
            if milestone:
                milestone_data = {
                    'milestone_title': milestone.get('title', ''),
                    'milestone_description': milestone.get('description', ''),
                    'milestone_state': milestone.get('state', ''),
                    'milestone_due_date': self.extract_datetime_components(milestone.get('due_on')).get('date', ''),
                    'milestone_created_date': self.extract_datetime_components(milestone.get('created_at')).get('date', ''),
                }
            else:
                milestone_data = {
                    'milestone_title': '',
                    'milestone_description': '',
                    'milestone_state': '',
                    'milestone_due_date': '',
                    'milestone_created_date': '',
                }
            
            # Extract image links from body
            body_text = issue.get('body', '') or ''
            image_links = self.extract_image_links(body_text)
            
            # Get comments if requested
            comments_data = {}
            if include_comments:
                comments = self.get_issue_comments(issue.get('number', 0))
                comments_data = {
                    'comments_count': len(comments),
                    'last_comment_date': '',
                    'last_comment_time': '',
                    'last_commenter': '',
                    'total_comment_length': 0,
                    'comment_authors': [],
                    'comment_images': []
                }
                
                if comments:
                    # Get last comment details
                    last_comment = comments[-1]
                    last_comment_dt = self.extract_datetime_components(last_comment.get('created_at'))
                    comments_data['last_comment_date'] = last_comment_dt['date']
                    comments_data['last_comment_time'] = last_comment_dt['time']
                    comments_data['last_commenter'] = last_comment.get('user', {}).get('login', '')
                    
                    # Aggregate comment data
                    comment_authors = set()
                    total_length = 0
                    all_comment_images = []
                    
                    for comment in comments:
                        comment_body = comment.get('body', '') or ''
                        total_length += len(comment_body)
                        comment_authors.add(comment.get('user', {}).get('login', ''))
                        all_comment_images.extend(self.extract_image_links(comment_body))
                    
                    comments_data['total_comment_length'] = total_length
                    comments_data['comment_authors'] = list(comment_authors)
                    comments_data['comment_images'] = all_comment_images
            else:
                comments_data = {
                    'comments_count': issue.get('comments', 0),
                    'last_comment_date': '',
                    'last_comment_time': '',
                    'last_commenter': '',
                    'total_comment_length': 0,
                    'comment_authors': [],
                    'comment_images': []
                }
            
            # Build comprehensive issue record
            processed_issue = {
                # Unique tracking
                'unique_id': unique_id,
                'export_timestamp': datetime.now(timezone.utc).isoformat(),
                
                # Basic issue information
                'issue_number': issue.get('number', ''),
                'title': issue.get('title', ''),
                'state': issue.get('state', ''),
                'locked': issue.get('locked', False),
                'active_lock_reason': issue.get('active_lock_reason', ''),
                
                # Author/Creator information
                'author_login': issue.get('user', {}).get('login', ''),
                'author_type': issue.get('user', {}).get('type', ''),
                'author_site_admin': issue.get('user', {}).get('site_admin', False),
                
                # Assignment information
                'assignees_logins': ', '.join(assignee_logins),
                'assignees_types': ', '.join(assignee_types),
                'assignees_count': len(assignees),
                
                # Labels information
                'labels_names': ', '.join(label_names),
                'labels_colors': ', '.join(label_colors),
                'labels_descriptions': ', '.join(label_descriptions),
                'labels_count': len(labels),
                
                # Milestone information
                **milestone_data,
                
                # Date and time fields (separated as requested)
                'created_date': created_dt['date'],
                'created_time': created_dt['time'],
                'created_timezone': created_dt['timezone'],
                'created_timestamp': created_dt['timestamp'],
                
                'updated_date': updated_dt['date'],
                'updated_time': updated_dt['time'],
                'updated_timezone': updated_dt['timezone'],
                'updated_timestamp': updated_dt['timestamp'],
                
                'closed_date': closed_dt['date'],
                'closed_time': closed_dt['time'],
                'closed_timezone': closed_dt['timezone'],
                'closed_timestamp': closed_dt['timestamp'],
                
                # Content information
                'body_length': len(body_text),
                'body_preview': body_text[:200] + '...' if len(body_text) > 200 else body_text,
                'body_full': body_text,
                
                # Image and media tracking
                'body_images': ', '.join(image_links),
                'body_images_count': len(image_links),
                
                # Comments information
                **comments_data,
                'comment_authors_list': ', '.join(comments_data.get('comment_authors', [])),
                'comment_images_list': ', '.join(comments_data.get('comment_images', [])),
                'comment_images_count': len(comments_data.get('comment_images', [])),
                
                # GitHub URLs and references
                'github_url': issue.get('html_url', ''),
                'api_url': issue.get('url', ''),
                'repository': f"{self.owner}/{self.repo}",
                
                # Activity metrics
                'days_open': self._calculate_days_open(created_dt['timestamp'], closed_dt['timestamp']),
                'days_since_last_update': self._calculate_days_since_update(updated_dt['timestamp']),
                
                # Raw data for ML processing
                'raw_json': json.dumps(issue, separators=(',', ':'))  # Compact JSON
            }
            
            processed_issues.append(processed_issue)
            
            # Small delay to be respectful to API
            if include_comments:
                time.sleep(0.1)
        
        return processed_issues
    
    def _calculate_days_open(self, created_str: str, closed_str: str) -> int:
        """Calculate number of days an issue was/has been open"""
        if not created_str:
            return 0
        
        try:
            created = datetime.fromisoformat(created_str.replace('Z', '+00:00'))
            if closed_str:
                closed = datetime.fromisoformat(closed_str.replace('Z', '+00:00'))
                return (closed - created).days
            else:
                # Still open
                return (datetime.now(timezone.utc) - created).days
        except (ValueError, AttributeError):
            return 0
    
    def _calculate_days_since_update(self, updated_str: str) -> int:
        """Calculate days since last update"""
        if not updated_str:
            return 0
        
        try:
            updated = datetime.fromisoformat(updated_str.replace('Z', '+00:00'))
            return (datetime.now(timezone.utc) - updated).days
        except (ValueError, AttributeError):
            return 0
    
    def get_output_filename(self, base_name: str = None) -> str:
        """
        Generate output filename with timestamp and size management
        
        Args:
            base_name: Custom base name for file
            
        Returns:
            Full path to output file
        """
        if not base_name:
            base_name = f"github_issues_{self.owner}_{self.repo}"
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{base_name}_{timestamp}.csv"
        
        return str(self.output_dir / filename)
    
    def check_file_size_limit(self, filepath: str) -> bool:
        """
        Check if file exceeds size limit
        
        Args:
            filepath: Path to file to check
            
        Returns:
            True if file is within limits, False if too large
        """
        if not os.path.exists(filepath):
            return True
        
        return os.path.getsize(filepath) < self.max_file_size_bytes
    
    def export_to_csv(self, issues: List[Dict[str, Any]], 
                     filename: str = None, append_mode: bool = False) -> str:
        """
        Export issues to CSV file with size management and append support
        
        Args:
            issues: List of processed issue dictionaries
            filename: Output filename (optional)
            append_mode: Whether to append to existing file
            
        Returns:
            Path to the created CSV file
        """
        processed_issues = self.process_issue_data(issues, include_comments=True)
        
        if not processed_issues:
            print("No issues to export")
            return ""
        
        # Generate filename if not provided
        if not filename:
            filename = self.get_output_filename()
        
        abs_path = os.path.abspath(filename)
        
        try:
            # Create DataFrame
            df = pd.DataFrame(processed_issues)
            
            # Handle append mode and file size limits
            if append_mode and os.path.exists(abs_path):
                if not self.check_file_size_limit(abs_path):
                    # File too large, create new one
                    print(f"File {abs_path} exceeds size limit, creating new file")
                    filename = self.get_output_filename()
                    abs_path = os.path.abspath(filename)
                    append_mode = False
            
            # Export to CSV
            mode = 'a' if append_mode else 'w'
            header = not (append_mode and os.path.exists(abs_path))
            
            df.to_csv(abs_path, mode=mode, index=False, encoding='utf-8', 
                     header=header, quoting=csv.QUOTE_MINIMAL)
            
            file_size = os.path.getsize(abs_path)
            action = "Appended to" if append_mode else "Exported"
            
            print(f"{action} {len(processed_issues)} issues to: {abs_path}")
            print(f"File size: {file_size:,} bytes ({file_size/1024/1024:.2f} MB)")
            
            # Verify file exists and provide summary
            if os.path.exists(abs_path):
                print("✓ File created successfully!")
                print(f"✓ Contains {len(df.columns)} columns of data")
                print(f"✓ Ready for LLM and ML processing")
            else:
                print("✗ File was not created!")
                
        except Exception as e:
            print(f"Error creating CSV file: {e}")
            print(f"Attempted to write to: {abs_path}")
            import traceback
            traceback.print_exc()
            return ""
            
        return abs_path


def main():
    """
    Main function to run the GitHub Issues Exporter
    
    This function can be called programmatically or as a scheduled job
    for regular data collection and grant tracking.
    """
    
    # Configuration - Set via environment variables for security
    GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")  # Optional for public repos
    REPO_OWNER = os.getenv("REPO_OWNER", "scores")
    REPO_NAME = os.getenv("REPO_NAME", "tech-projects")
    OUTPUT_DIR = os.getenv("OUTPUT_DIR", "github_exports")
    MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "50"))
    APPEND_MODE = os.getenv("APPEND_MODE", "false").lower() == "true"
    
    # Validation
    if not REPO_OWNER or not REPO_NAME:
        print("Error: REPO_OWNER and REPO_NAME must be set")
        print("Set them as environment variables or update the script")
        return
    
    print(f"Starting GitHub Issues Export for {REPO_OWNER}/{REPO_NAME}")
    print(f"Output directory: {OUTPUT_DIR}")
    print(f"Max file size: {MAX_FILE_SIZE_MB} MB")
    print(f"Append mode: {APPEND_MODE}")
    print(f"Timestamp: {datetime.now().isoformat()}")
    print("-" * 60)
    
    try:
        # Initialize exporter with environment variables
        exporter = GitHubIssuesExporter(
            token=GITHUB_TOKEN,
            owner=REPO_OWNER,
            repo=REPO_NAME,
            output_dir=OUTPUT_DIR,
            max_file_size_mb=MAX_FILE_SIZE_MB
        )
        
        # Fetch all issues
        print("Step 1: Fetching issues from GitHub API...")
        issues = exporter.get_all_issues(state="all")
        
        if not issues:
            print("No issues found in the repository")
            return
        
        # Export to CSV
        print("Step 2: Processing and exporting data...")
        csv_file = exporter.export_to_csv(issues, append_mode=APPEND_MODE)
        
        if csv_file:
            print("-" * 60)
            print("✓ Export completed successfully!")
            print(f"✓ Data exported to: {csv_file}")
            
        else:
            print("✗ Export failed - check error messages above")
            
    except Exception as e:
        print(f"Fatal error occurred: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()