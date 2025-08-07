# GitHub Issues Exporter

A comprehensive Python tool for exporting GitHub repository issues to CSV format, specifically designed for SCORES Tech projects to track volunteer work, measure progress, and support grant reporting.

## 🎯 What This Tool Does

Transform your GitHub issues into powerful data insights:
- **Track volunteer contributions** with detailed metrics
- **Generate grant reports** with comprehensive work documentation  
- **Measure project progress** across all repository activity
- **Enable AI analysis** with LLM and ML-ready data format
- **Maintain historical records** with unique lifecycle tracking

## ✨ Key Features

- **Complete Data Extraction** - Captures ALL GitHub issue fields plus calculated metrics
- **Smart Append Mode** - Add new data to existing files without duplicates
- **Automatic File Management** - Creates new files when size limits reached
- **Unique Tracking IDs** - Stable identifiers for lifecycle analysis
- **Separated Date/Time Fields** - Individual columns for precise time analysis
- **Image Link Detection** - Extracts graphics and media references
- **Comment Analysis** - Full engagement metrics and author tracking
- **Multi-Platform Ready** - Runs on GCP, AWS, Google Workspace, Salesforce Data Cloud

## 🚀 Quick Start

### 1. Install Dependencies

```bash
pip install requests pandas python-dotenv
```

### 2. Configure Your Settings

Create a `.env` file in your project directory:

```bash
# Required - Your repository information
REPO_OWNER=your-organization-name
REPO_NAME=your-repository-name

# Optional - Enhance functionality
GITHUB_TOKEN=your_personal_access_token
OUTPUT_DIR=github_exports
MAX_FILE_SIZE_MB=50
APPEND_MODE=true
```

### 3. Run the Export

```bash
python github_issues_exporter.py
```

**That's it!** Your issues are now exported to CSV format ready for analysis.

## 📊 What Gets Exported

Over 40 data points per issue including:

### Core Information
- Issue number, title, state, and repository details
- Author information and assignee tracking
- Labels, milestones, and organizational data

### Temporal Analysis (Separate Fields)
- Created date, time, and timezone
- Updated date, time, and timezone  
- Closed date, time, and timezone
- Days open and time since last update

### Content & Engagement
- Full issue description and character counts
- Comment analysis with author tracking
- Image and media link extraction
- Engagement metrics and activity patterns

### Tracking & Analytics
- Unique stable ID for lifecycle tracking
- Export timestamps for data versioning
- GitHub URLs and API references
- Complete raw JSON for advanced analysis

## 🔧 Configuration Guide

| Setting | Description | Default | Example |
|---------|-------------|---------|---------|
| `REPO_OWNER` | GitHub organization/username | **Required** | `scores` |
| `REPO_NAME` | Repository name | **Required** | `tech-projects` |
| `GITHUB_TOKEN` | Personal access token | Optional | `ghp_abc123...` |
| `OUTPUT_DIR` | Export directory | `github_exports` | `./data/exports` |
| `MAX_FILE_SIZE_MB` | File size limit | `50` | `100` |
| `APPEND_MODE` | Append vs new files | `false` | `true` |

## 🔑 GitHub Token Setup

**For private repos or higher API limits (recommended):**

1. Go to GitHub.com → Settings → Developer settings → Personal access tokens → Tokens (classic)
2. Generate new token with `repo` scope
3. Add to `.env` file: `GITHUB_TOKEN=your_token_here`

**Benefits:**
- 5,000 API requests/hour (vs 60 without token)
- Access to private repositories
- Faster processing for large repositories

## 📁 File Management

### Automatic Naming
```
github_issues_organization_repository_20241201_143022.csv
```

### Append Mode Behavior
- `APPEND_MODE=false`: Always creates new timestamped files
- `APPEND_MODE=true`: Adds to existing file, creates new if size limit exceeded

### Size Management
When files exceed the limit, new files are automatically created:
```
github_issues_scores_techprojects_20241201_143022.csv  (50.1 MB - Full)
github_issues_scores_techprojects_20241201_150845.csv  (New file started)
```


### With Python Analytics
```python
import pandas as pd

# Load your exported data
df = pd.read_csv('github_issues_scores_techprojects_20241201_143022.csv')

# Analyze volunteer productivity
productivity = df.groupby('assignees_logins').agg({
    'days_open': 'mean',
    'comments_count': 'sum',
    'issue_number': 'count'
}).rename(columns={'issue_number': 'issues_handled'})

# Find high-engagement issues
high_engagement = df.nlargest(10, 'comments_count')[['title', 'assignees_logins', 'comments_count']]

# Track project momentum
monthly_issues = df.groupby(df['created_date'].str[:7])['issue_number'].count()
```

## 📈 Grant Reporting Features

### Volunteer Work Measurement
- **Individual Contributions**: Track issues handled per volunteer
- **Time Investment**: Calculate days spent on issues
- **Collaboration Metrics**: Measure comment engagement and teamwork
- **Skill Assessment**: Analyze issue types and complexity handled

### Progress Tracking
- **Milestone Achievement**: Link issues to project milestones
- **Timeline Analysis**: Track project velocity over time
- **Resource Allocation**: Understand volunteer time distribution
- **Impact Measurement**: Quantify work completed vs planned

### Data Export for Reports
- **Excel Compatible**: CSV format opens directly in spreadsheet software
- **Database Ready**: Import into any SQL database or analytics platform
- **Visualization Ready**: Perfect for charts, graphs, and dashboards
- **Audit Trail**: Complete historical record with unique tracking IDs

## 🔍 Troubleshooting

### Common Issues & Solutions

**"No issues found in repository"**
- ✅ Verify `REPO_OWNER` and `REPO_NAME` are correct
- ✅ Check repository exists and is accessible
- ✅ For private repos, ensure `GITHUB_TOKEN` has proper scope

**"API rate limit exceeded"**  
- ✅ Add `GITHUB_TOKEN` for 5000/hour limit (vs 60/hour)
- ✅ Reduce export frequency for very large repositories
- ✅ Consider filtering by date range for initial setup

**"Permission denied" errors**
- ✅ Ensure token has `repo` scope for private repositories  
- ✅ Check output directory has write permissions
- ✅ Verify repository access permissions

**Large repositories processing slowly**
- ✅ This is normal - tool shows progress as it works
- ✅ Consider running during off-peak hours
- ✅ Enable `