# Quick Start Guide - Petabyte Agent

## Installation

### Option 1: Using the Executable (Recommended)

1. Download `PetabyteAgent.exe`
2. Run the executable
3. Open http://127.0.0.1:5000 in your browser
4. Configure your API key in the UI

### Option 2: From Source

1. **Install Python 3.8+**

2. **Install dependencies:**
   ```bash
   cd lumaris_agent-main
   pip install -r requirements.txt
   ```

3. **Configure:**
   ```bash
   # Copy example env file
   cp .env.example .env
   
   # Edit .env and add your API key
   # PETABYTE_API_KEY=your_api_key_here
   ```

4. **Run the agent:**
   ```bash
   python main.py
   ```

5. **Access the UI:**
   Open http://127.0.0.1:5000 in your browser

## Getting Your API Key

1. Register at https://petabyte.market
2. Log in to your account
3. Navigate to API settings
4. Generate an API key
5. Copy the key to the agent configuration

## First Steps

1. **Start the Agent**
   - Run `PetabyteAgent.exe` or `python main.py`
   - The agent will start automatically

2. **Access the Dashboard**
   - Open http://127.0.0.1:5000
   - You'll see the agent status

3. **Configure API Connection**
   - Click "Edit Config" in the UI
   - Enter your API key
   - Enter a unique Agent ID (or leave blank for auto-generation)
   - Click "Save"

4. **Monitor Activity**
   - Watch the dashboard for real-time updates
   - Check the activity log for task execution
   - View statistics (completed tasks, uptime, etc.)

## Understanding the Dashboard

### Status Card
- **Status**: Online/Offline indicator
- **Agent ID**: Your unique agent identifier
- **API Connection**: Connection status to Api.petabyte.market
- **Uptime**: How long the agent has been running

### Task Statistics
- **Completed**: Number of successfully completed tasks
- **Failed**: Number of failed tasks
- **Current Task**: Currently executing task (if any)
- **Last Heartbeat**: Last communication with API

### Configuration
- **API URL**: The API server address
- **Edit Config**: Update API key and Agent ID

## Task Execution

### Notebook Tasks
- Automatically executed when received
- Python code runs locally
- Results sent back to API
- View progress in activity log

### VM Tasks
- Docker containers launched (Windows)
- VM details sent to API
- Connection information available to buyers

## Troubleshooting

### Agent Not Connecting
- Check your API key is correct
- Verify internet connection
- Ensure Api.petabyte.market is accessible
- Check Windows Firewall settings

### Tasks Not Executing
- Verify Python is installed correctly
- Check activity log for error messages
- Ensure all dependencies are installed

### UI Not Loading
- Check if port 5000 is available
- Try a different browser
- Check Windows Firewall
- Review `petabyte_agent.log` for errors

## Building the Executable

If you want to build your own .exe:

```bash
pip install pyinstaller
python build_exe.py
```

The executable will be in the `dist` folder.

## Support

- Website: https://petabyte.market
- Documentation: See README.md
- Issues: Check activity log in UI

## Next Steps

1. Keep the agent running to receive tasks
2. Monitor performance in the dashboard
3. Adjust configuration as needed
4. Check for updates regularly

Happy resource sharing! 

