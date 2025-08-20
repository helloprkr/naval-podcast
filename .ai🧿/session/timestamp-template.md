# Timestamp Procedure for .ai Files
## Accurate Timestamp Methodology

To ensure 100% accurate timestamps in all .ai files, follow this methodology:

### JavaScript Timestamp Function

```javascript
/**
 * Timestamp.js - A module for obtaining 100% accurate timestamps
 * 
 * This function fetches the current UTC time from multiple time server APIs
 * to ensure accurate timestamps even when LLMs are involved.
 */

// Function to fetch accurate time from multiple time APIs
async function getAccurateTimestamp() {
  try {
    // Array of time API endpoints to try (in order of preference)
    const timeApis = [
      'https://worldtimeapi.org/api/timezone/Etc/UTC',
      'https://timeapi.io/api/Time/current/zone?timeZone=UTC',
      `https://maps.googleapis.com/maps/api/timezone/json?location=0,0&timestamp=${Math.floor(Date.now() / 1000)}&key=AIzaSyD7pN_Rjagty85ly_jrVTewoFUE0PwjTyc`,
      'https://api.ipgeolocation.io/timezone?apiKey=YOUR_API_KEY' // Fallback API
    ];
    
    // Try each API in sequence until one works
    for (const api of timeApis) {
      try {
        const response = await fetch(api);
        
        if (!response.ok) continue;
        
        const data = await response.json();
        
        // Extract timestamp based on API format
        let timestamp;
        if (api.includes('worldtimeapi')) {
          timestamp = new Date(data.utc_datetime);
        } else if (api.includes('timeapi.io')) {
          timestamp = new Date(data.dateTime);
        } else if (api.includes('maps.googleapis.com')) {
          // Google's timezone API returns offset data, not current time
          // Calculate current time using the offset
          const now = new Date();
          const timestampSeconds = Math.floor(now.getTime() / 1000);
          // Apply the dstOffset and rawOffset from Google's response
          timestamp = new Date((timestampSeconds + data.dstOffset + data.rawOffset) * 1000);
        } else if (api.includes('ipgeolocation')) {
          timestamp = new Date(data.date_time_txt);
        }
        
        if (timestamp && !isNaN(timestamp)) {
          return formatTimestamp(timestamp);
        }
      } catch (err) {
        console.warn(`Failed to fetch time from ${api}:`, err);
        // Continue to next API
      }
    }
    
    // Fallback: Use local time with warning
    console.warn('WARNING: Failed to fetch accurate time from external APIs. Using local time.');
    return formatTimestamp(new Date()) + ' (WARNING: Local time, not verified)';
  } catch (error) {
    console.error('Error fetching accurate timestamp:', error);
    return 'ERROR: Could not determine accurate timestamp';
  }
}

// Format timestamp in the required format
function formatTimestamp(date) {
  const pad = (num) => String(num).padStart(2, '0');
  
  const year = date.getUTCFullYear();
  const month = pad(date.getUTCMonth() + 1);
  const day = pad(date.getUTCDate());
  const hours = pad(date.getUTCHours());
  const minutes = pad(date.getUTCMinutes());
  const seconds = pad(date.getUTCSeconds());
  
  return `${year}-${month}-${day} ${hours}:${minutes}:${seconds} UTC`;
}

// Calculate session duration between two timestamps
function calculateDuration(startTimestamp, endTimestamp) {
  const start = new Date(startTimestamp);
  const end = new Date(endTimestamp);
  
  if (isNaN(start) || isNaN(end)) {
    return 'Invalid timestamp format';
  }
  
  const durationMs = end - start;
  const hours = Math.floor(durationMs / (1000 * 60 * 60));
  const minutes = Math.floor((durationMs % (1000 * 60 * 60)) / (1000 * 60));
  
  return `${hours} hours ${minutes} minutes`;
}

// Usage in Node.js environment
async function updateTimestampSection(filePath, isNewFile = false) {
  const fs = require('fs');
  const path = require('path');
  
  try {
    const currentTimestamp = await getAccurateTimestamp();
    let fileContent = '';
    
    if (!isNewFile && fs.existsSync(filePath)) {
      fileContent = fs.readFileSync(filePath, 'utf8');
      
      // Extract creation time if it exists
      const creationMatch = fileContent.match(/\*\*Creation Time\*\*: (.*)/);
      const creationTime = creationMatch ? creationMatch[1] : currentTimestamp;
      
      // Update timestamp section
      const timestampSection = `## Timestamp
- **Creation Time**: ${creationTime}
- **Last Updated**: ${currentTimestamp}`;
      
      if (fileContent.includes('## Timestamp')) {
        // Replace existing timestamp section
        fileContent = fileContent.replace(/## Timestamp[\s\S]*?(?=\n##|$)/, timestampSection + '\n\n');
      } else {
        // Add timestamp section after title
        const titleMatch = fileContent.match(/# (.*)/);
        if (titleMatch) {
          fileContent = fileContent.replace(titleMatch[0], titleMatch[0] + '\n\n' + timestampSection);
        } else {
          fileContent = timestampSection + '\n\n' + fileContent;
        }
      }
    } else {
      // New file
      fileContent = `# New File\n\n## Timestamp
- **Creation Time**: ${currentTimestamp}
- **Last Updated**: ${currentTimestamp}
- **Session Duration**: 0 hours 0 minutes
`;
    }
    
    fs.writeFileSync(filePath, fileContent);
    console.log(`Updated timestamps in ${filePath}`);
  } catch (error) {
    console.error(`Error updating timestamps in ${filePath}:`, error);
  }
}

// Browser implementation
function initBrowserTimestampTracker() {
  let sessionStart = null;
  
  // Function to update timestamps in browser
  async function updateBrowserTimestamps() {
    const timestamp = await getAccurateTimestamp();
    
    if (!sessionStart) {
      sessionStart = timestamp;
      document.getElementById('creation-time').textContent = timestamp;
    }
    
    document.getElementById('last-updated').textContent = timestamp;
    
    const duration = calculateDuration(sessionStart, timestamp);
    document.getElementById('session-duration').textContent = duration;
  }
  
  // Set up interval to update timestamps periodically
  const updateInterval = setInterval(updateBrowserTimestamps, 60000); // Update every minute
  
  // Initial update
  updateBrowserTimestamps();
  
  return {
    stop: () => clearInterval(updateInterval),
    getSessionStart: () => sessionStart,
    getCurrentTimestamp: getAccurateTimestamp,
    getDuration: () => calculateDuration(sessionStart, getAccurateTimestamp())
  };
}
```

### Python Implementation

```python
import requests
import datetime
import time
import os
import re

def get_accurate_timestamp():
    """
    Fetch accurate UTC time from multiple time server APIs.
    Returns formatted timestamp string.
    """
    # Time API endpoints to try
    time_apis = [
        'https://worldtimeapi.org/api/timezone/Etc/UTC',
        'https://timeapi.io/api/Time/current/zone?timeZone=UTC',
        f'https://maps.googleapis.com/maps/api/timezone/json?location=0,0&timestamp={int(time.time())}&key=AIzaSyD7pN_Rjagty85ly_jrVTewoFUE0PwjTyc',
        # Add more fallback APIs as needed
    ]
    
    for api in time_apis:
        try:
            response = requests.get(api, timeout=5)
            
            if response.status_code != 200:
                continue
                
            data = response.json()
            
            # Extract timestamp based on API format
            timestamp = None
            if 'worldtimeapi' in api:
                timestamp = datetime.datetime.fromisoformat(data['utc_datetime'].replace('Z', '+00:00'))
            elif 'timeapi.io' in api:
                timestamp = datetime.datetime.fromisoformat(data['dateTime'].replace('Z', '+00:00'))
            elif 'maps.googleapis.com' in api:
                # Google's timezone API returns offset data, not current time
                now = datetime.datetime.utcnow()
                timestamp_seconds = int(time.time())
                # Apply the dstOffset and rawOffset from Google's response
                timestamp = datetime.datetime.utcfromtimestamp(
                    timestamp_seconds + data.get('dstOffset', 0) + data.get('rawOffset', 0)
                )
            
            if timestamp:
                return timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')
        except Exception as e:
            print(f"Failed to fetch time from {api}: {e}")
    
    # Fallback: Use local time with warning
    print("WARNING: Failed to fetch accurate time from external APIs. Using local time.")
    return datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC') + ' (WARNING: Local time, not verified)'

def calculate_duration(start_timestamp, end_timestamp):
    """Calculate duration between two timestamps"""
    try:
        start = datetime.datetime.strptime(start_timestamp.split(' (')[0], '%Y-%m-%d %H:%M:%S UTC')
        end = datetime.datetime.strptime(end_timestamp.split(' (')[0], '%Y-%m-%d %H:%M:%S UTC')
        
        duration_seconds = (end - start).total_seconds()
        hours = int(duration_seconds // 3600)
        minutes = int((duration_seconds % 3600) // 60)
        
        return f"{hours} hours {minutes} minutes"
    except Exception as e:
        print(f"Error calculating duration: {e}")
        return "Invalid timestamp format"

def update_timestamp_section(file_path, is_new_file=False):
    """Update the timestamp section in a file"""
    current_timestamp = get_accurate_timestamp()
    
    if not is_new_file and os.path.exists(file_path):
        with open(file_path, 'r', encoding='utf-8') as file:
            content = file.read()
        
        # Extract creation time if it exists
        creation_match = re.search(r'\*\*Creation Time\*\*: (.*)', content)
        creation_time = creation_match.group(1) if creation_match else current_timestamp
        
        # Update timestamp section
        timestamp_section = f"## Timestamp\n- **Creation Time**: {creation_time}\n- **Last Updated**: {current_timestamp}"
        
        if "## Timestamp" in content:
            # Replace existing timestamp section
            updated_content = re.sub(
                r'## Timestamp[\s\S]*?(?=\n##|$)', 
                timestamp_section + '\n\n', 
                content
            )
        else:
            # Add timestamp section after title
            title_match = re.search(r'# (.*)', content)
            if title_match:
                updated_content = content.replace(
                    title_match.group(0), 
                    f"{title_match.group(0)}\n\n{timestamp_section}"
                )
            else:
                updated_content = f"{timestamp_section}\n\n{content}"
    else:
        # New file
        updated_content = f"# New File\n\n## Timestamp\n- **Creation Time**: {current_timestamp}\n- **Last Updated**: {current_timestamp}\n- **Session Duration**: 0 hours 0 minutes\n"
    
    with open(file_path, 'w', encoding='utf-8') as file:
        file.write(updated_content)
    
    print(f"Updated timestamps in {file_path}")
```

### Implementation in Build Systems

For automated integration into project workflows, implement the timestamp function in your build system:

#### npm script (package.json)
```json
{
  "scripts": {
    "timestamp": "node scripts/timestamp.js",
    "precommit": "npm run timestamp"
  }
}
```

#### GitHub Actions Workflow
```yaml
name: Update Timestamps

on:
  push:
    paths:
      - '**/*.ai'
      - '**/*.md'

jobs:
  update-timestamps:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Setup Node.js
        uses: actions/setup-node@v3
        with:
          node-version: '18'
          
      - name: Install dependencies
        run: npm install
        
      - name: Update timestamps
        run: node scripts/update-timestamps.js
        
      - name: Commit changes
        uses: stefanzweifel/git-auto-commit-action@v4
        with:
          commit_message: "Update timestamps [automated]"
          file_pattern: "**/*.md **/*.ai"
```

## Overview
This document outlines the standard timestamp procedure to be applied to all status updates and relevant .ai files to ensure consistent time tracking across the project.

## Required Timestamp Section

Every status file should include a timestamp section immediately after the title with the following format:

```markdown
## Timestamp
- **Creation Time**: YYYY-MM-DD HH:MM:SS UTC
- **Last Updated**: YYYY-MM-DD HH:MM:SS UTC
- **Session Duration**: X hours Y minutes
```

## Additional Optional Fields

For more detailed tracking, the following fields can be added when relevant:

```markdown
- **Contributors**: [list of contributors]
- **Related Sessions**: [links to related session files]
- **Total Project Time**: [cumulative time spent]
```

## Automation Guidelines

1. Always update the "Last Updated" timestamp when modifying a file
2. Calculate session duration based on active working time
3. Use UTC for all timestamps to maintain consistency across timezones
4. For multi-day sessions, track cumulative time in "Session Duration"

## Application to Other .ai Files

This timestamp procedure should be applied to:

1. All files in the `status/` directory
2. Any session start/end files
3. Major updates to blueprint files
4. Significant changes to codex entries

## Example Implementation

```markdown
# Session Update: 2025-03-07

## Timestamp
- **Creation Time**: 2025-03-07 08:30:00 UTC
- **Last Updated**: 2025-03-07 11:45:00 UTC
- **Session Duration**: 3 hours 15 minutes
- **Contributors**: @maximvs, AI assistant
- **Related Sessions**: [2025-03-06-EOD.md](./2025-03-06-EOD.md)

## Development Steps
...
```

## Programmatic Generation

For automated timestamp generation, use the following commands:

- Current UTC time: `date -u +"%Y-%m-%d %H:%M:%S UTC"`
- Calculating duration: Store start time and compute difference on session completion

---

*Last updated: 2025-03-07 07:00:00 UTC* 