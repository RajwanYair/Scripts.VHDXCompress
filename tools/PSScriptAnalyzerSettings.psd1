# PowerShell Script Analyzer Settings
# This file configures PSScriptAnalyzer for consistent code quality

@{
    # Include all default rules
    IncludeDefaultRules = $true
    
    # Exclude specific rules that may not apply to this script
    ExcludeRules = @(
        'PSAvoidUsingWriteHost'  # We use Write-Host for colored console output
        'PSUseBOMForUnicodeEncodedFile'  # Not required for our use case
    )
    
    # Set severity levels
    Severity = @('Error', 'Warning', 'Information')
    
    # Rule-specific settings
    Rules = @{
        PSPlaceOpenBrace = @{
            Enable = $true
            OnSameLine = $true
            NewLineAfter = $true
            IgnoreOneLineBlock = $true
        }
        
        PSPlaceCloseBrace = @{
            Enable = $true
            NewLineAfter = $false
            IgnoreOneLineBlock = $true
            NoEmptyLineBefore = $false
        }
        
        PSUseConsistentIndentation = @{
            Enable = $true
            Kind = 'space'
            IndentationSize = 4
        }
        
        PSUseConsistentWhitespace = @{
            Enable = $true
            CheckInnerBrace = $true
            CheckOpenBrace = $true
            CheckOpenParen = $true
            CheckOperator = $true
            CheckPipe = $true
            CheckSeparator = $true
        }
        
        PSAlignAssignmentStatement = @{
            Enable = $true
            CheckHashtable = $true
        }
        
        PSAvoidLongLines = @{
            Enable = $true
            MaximumLineLength = 120
        }
        
        PSUseCorrectCasing = @{
            Enable = $true
        }
    }
}