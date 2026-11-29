[CmdletBinding()]
param(
    [switch]$SkipIntegration,
    [switch]$SkipFrontend
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$apiRoot = Join-Path $projectRoot "api"
$python = Join-Path $apiRoot ".venv\Scripts\python.exe"
$alembic = Join-Path $apiRoot ".venv\Scripts\alembic.exe"
$frontendRoot = Join-Path (Split-Path -Parent $projectRoot) "kuzuozhou-web"
$mysqlContainer = "kuzuozhou-mysql"
$testDatabase = "kuzuozhou_quality_test"
$rootPassword = if ($env:MYSQL_ROOT_PASSWORD) { $env:MYSQL_ROOT_PASSWORD } else { "root" }
$env:SETTINGS_SOURCE = "env"

function Invoke-Checked {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][scriptblock]$Action
    )

    Write-Host "==> $Name"
    & $Action
    if ($LASTEXITCODE -ne 0) {
        throw "$Name 失败，退出码 $LASTEXITCODE"
    }
}

function Set-ProcessEnvironment {
    param([hashtable]$Values)

    foreach ($entry in $Values.GetEnumerator()) {
        [Environment]::SetEnvironmentVariable($entry.Key, [string]$entry.Value, "Process")
    }
}

function Restore-ProcessEnvironment {
    param([hashtable]$Values)

    foreach ($entry in $Values.GetEnumerator()) {
        [Environment]::SetEnvironmentVariable($entry.Key, $entry.Value, "Process")
    }
}

if (-not (Test-Path -LiteralPath $python)) {
    throw "未找到后端虚拟环境：$python"
}

Push-Location $apiRoot
try {
    Invoke-Checked "后端 Python 编译" {
        & $python -m compileall -q $apiRoot
    }
    Invoke-Checked "后端依赖完整性" {
        & $python -m pip check
    }
    Invoke-Checked "Alembic 模型与迁移一致性" {
        & $alembic check
    }

    if (-not $SkipIntegration) {
        $containerRunning = docker inspect --format "{{.State.Running}}" $mysqlContainer 2>$null
        if ($LASTEXITCODE -ne 0 -or $containerRunning -ne "true") {
            throw "MySQL 容器 $mysqlContainer 未运行，请先执行 docker compose up -d"
        }

        & docker exec -e "MYSQL_PWD=$rootPassword" $mysqlContainer mysql -uroot -e `
            "DROP DATABASE IF EXISTS $testDatabase; CREATE DATABASE $testDatabase CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;"
        if ($LASTEXITCODE -ne 0) {
            throw "创建隔离测试数据库失败"
        }

        $envNames = @(
            "MYSQL_DATABASE",
            "MYSQL_USER",
            "MYSQL_PASSWORD",
            "KUZUOZHOU_TEST_DATABASE"
        )
        $previousEnvironment = @{}
        foreach ($name in $envNames) {
            $previousEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, "Process")
        }

        try {
            Set-ProcessEnvironment @{
                MYSQL_DATABASE = $testDatabase
                MYSQL_USER = "root"
                MYSQL_PASSWORD = $rootPassword
                KUZUOZHOU_TEST_DATABASE = "1"
            }
            Invoke-Checked "隔离数据库迁移" {
                & $alembic upgrade head
            }
            Invoke-Checked "后端集成测试" {
                & $python -m unittest discover -s tests -p "test_*.py" -v
            }
        } finally {
            Restore-ProcessEnvironment $previousEnvironment
            & docker exec -e "MYSQL_PWD=$rootPassword" $mysqlContainer mysql -uroot -e `
                "DROP DATABASE IF EXISTS $testDatabase;"
            if ($LASTEXITCODE -ne 0) {
                Write-Warning "清理隔离测试数据库 $testDatabase 失败"
            }
        }
    } else {
        Write-Host "==> 已跳过隔离数据库集成测试"
    }
} finally {
    Pop-Location
}

if (-not $SkipFrontend) {
    if (-not (Test-Path -LiteralPath $frontendRoot)) {
        throw "未找到前端仓库：$frontendRoot"
    }
    Push-Location $frontendRoot
    try {
        Invoke-Checked "前端代码检查" {
            & npm.cmd run lint
        }
        Invoke-Checked "前端生产构建" {
            & npm.cmd run build
        }
        Invoke-Checked "前端 Git 空白检查" {
            & git diff --check
        }
    } finally {
        Pop-Location
    }
} else {
    Write-Host "==> 已跳过前端检查"
}

Push-Location $projectRoot
try {
    Invoke-Checked "主仓库 Git 空白检查" {
        & git diff --check
    }
} finally {
    Pop-Location
}

Write-Host "质量检查全部通过。"
