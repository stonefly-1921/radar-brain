# Radar Monitor Backend Watchdog
# Checks backend and gateway health every minute, restarts if down
# Windows Task Scheduler: schtasks /create /tn "RadarMonitorWatchdog" /tr "powershell -ExecutionPolicy Bypass -File E:\radarmonitornew\backend\watchdog.ps1" /sc minute /mo 1

$BackendDir = "E:\radarmonitornew\backend"
$ApiUrl = "http://localhost:8000/api/state"
$GatewayPort = 18789
$OllamaBin = "$env:USERPROFILE\AppData\Roaming\npm\openclaw.cmd"
$LogFile = "$BackendDir\watchdog.log"

function Write-Log {
    param([string]$msg)
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    "$ts $msg" | Out-File -Append -FilePath $LogFile -Encoding UTF8
}

# ============================================
# Check Backend (port 8000)
# ============================================
$backendRunning = $false
try {
    $resp = Invoke-WebRequest -Uri $ApiUrl -TimeoutSec 5 -UseBasicParsing
    if ($resp.StatusCode -eq 200) {
        $backendRunning = $true
    }
} catch {
    $backendRunning = $false
}

if (-not $backendRunning) {
    Write-Log "[WARN] Backend not responding, attempting restart..."

    # Kill existing python processes on port 8000
    $existing = Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue
    if ($existing) {
        $pids = $existing.OwningProcess
        foreach ($pid in $pids) {
            $proc = Get-Process -Id $pid -ErrorAction SilentlyContinue
            if ($proc) {
                Write-Log "[INFO] Stopping process PID=$pid"
                Stop-Process -Id $pid -Force -ErrorAction SilentlyContinue
            }
        }
    }

    Start-Sleep -Seconds 3

    # Restart backend
    Write-Log "[INFO] Starting backend..."
    Start-Process -FilePath "python" -ArgumentList "-m uvicorn api:app --host 0.0.0.0 --port 8000" -WorkingDirectory $BackendDir -WindowStyle Hidden
    Start-Sleep -Seconds 3

    # Verify it came up
    try {
        $verify = Invoke-WebRequest -Uri $ApiUrl -TimeoutSec 5 -UseBasicParsing
        if ($verify.StatusCode -eq 200) {
            Write-Log "[OK] Backend restarted successfully"
        } else {
            Write-Log "[ERROR] Backend restart may have failed"
        }
    } catch {
        Write-Log "[ERROR] Backend restart verification failed: $($_.Exception.Message)"
    }
} else {
    Write-Log "[OK] Backend healthy"
}

# ============================================
# Check Gateway (port 18789)
# ============================================
$gatewayRunning = $false
try {
    $conn = Test-NetConnection -ComputerName "127.0.0.1" -Port $GatewayPort -WarningAction SilentlyContinue -ErrorAction SilentlyContinue
    if ($conn.TcpTestSucceeded) {
        $gatewayRunning = $true
    }
} catch {
    $gatewayRunning = $false
}

if (-not $gatewayRunning) {
    Write-Log "[WARN] Gateway not responding on port $GatewayPort, attempting restart..."

    # Kill existing processes on port 18789
    $existing = Get-NetTCPConnection -LocalPort $GatewayPort -ErrorAction SilentlyContinue
    if ($existing) {
        $pids = $existing.OwningProcess
        foreach ($pid in $pids) {
            $proc = Get-Process -Id $pid -ErrorAction SilentlyContinue
            if ($proc) {
                Write-Log "[INFO] Stopping gateway process PID=$pid"
                Stop-Process -Id $pid -Force -ErrorAction SilentlyContinue
            }
        }
    }

    Start-Sleep -Seconds 3

    # Restart Gateway using full path
    Write-Log "[INFO] Starting Gateway via $OllamaBin..."
    Start-Process -FilePath "cmd.exe" -ArgumentList "/c", " `"$OllamaBin`" gateway start" -WorkingDirectory $BackendDir -WindowStyle Hidden -NoNewWindow
    Start-Sleep -Seconds 5

    # Verify it came up
    try {
        $conn2 = Test-NetConnection -ComputerName "127.0.0.1" -Port $GatewayPort -WarningAction SilentlyContinue -ErrorAction SilentlyContinue
        if ($conn2.TcpTestSucceeded) {
            Write-Log "[OK] Gateway restarted successfully"
        } else {
            Write-Log "[ERROR] Gateway restart may have failed (port still not listening)"
        }
    } catch {
        Write-Log "[ERROR] Gateway restart verification failed: $($_.Exception.Message)"
    }
} else {
    Write-Log "[OK] Gateway healthy"
}
