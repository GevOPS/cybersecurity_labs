#!/usr/bin/env python3
from flask import Flask, render_template_string, jsonify, request
import subprocess
import json
from datetime import datetime, date, timedelta
import threading
import time
import re
import os

app = Flask(__name__)

# Վտանգավորության սանդղակ (1-10, որտեղ 10-ը ամենավտանգավորն է)
THREAT_PATTERNS = [
    # Մակարդակ 10: Կրիտիկական անվտանգության սխալներ
    {'pattern': r'failed.*password|authentication failure|bruteforce|login failed',
     'threat_level': 10, 'category': 'Անվտանգություն', 'color': '#ff0000'},
    
    # Մակարդակ 9: Root մուտք/արտոնություններ
    {'pattern': r'sudo.*root|privilege escalation|su root|uid=0',
     'threat_level': 9, 'category': 'Արտոնություններ', 'color': '#ff3300'},
    
    # Մակարդակ 8: Պորտի սկանավորում/հարձակումներ
    {'pattern': r'port scan|syn flood|ddos attack|malicious ip',
     'threat_level': 8, 'category': 'Ցանցային հարձակում', 'color': '#ff6600'},
    
    # Մակարդակ 7: SSH հարցումներ
    {'pattern': r'ssh.*invalid|ssh.*connection|sshd.*fail',
     'threat_level': 7, 'category': 'SSH Հարձակում', 'color': '#ff9900'},
    
    # Մակարդակ 6: Ֆայլային համակարգի մուտք
    {'pattern': r'permission denied|access denied|forbidden|chmod.*777',
     'threat_level': 6, 'category': 'Մուտքի սխալ', 'color': '#ffcc00'},
    
    # Մակարդակ 5: Կրիտիկական սխալներ
    {'pattern': r'kernel panic|segmentation fault|out of memory|system crash',
     'threat_level': 5, 'category': 'Համակարգային սխալ', 'color': '#ffff00'},
    
    # Մակարդակ 4: Database սխալներ
    {'pattern': r'sql injection|database error|mysql fail|postgresql error',
     'threat_level': 4, 'category': 'Տվյալների բազա', 'color': '#ccff00'},
    
    # Մակարդակ 3: Web սերվերի սխալներ
    {'pattern': r'apache.*error|nginx.*error|http.*exploit|web attack',
     'threat_level': 3, 'category': 'Web Հարձակում', 'color': '#99ff00'},
    
    # Մակարդակ 2: Սովորական սխալներ
    {'pattern': r'error:|failed:|exception|timeout',
     'threat_level': 2, 'category': 'Ծրագրային սխալ', 'color': '#66ff00'},
    
    # Մակարդակ 1: Զգուշացումներ
    {'pattern': r'warning:|deprecated|slow response|high load',
     'threat_level': 1, 'category': 'Զգուշացում', 'color': '#33ff00'},
    
    # Մակարդակ 0: Տեղեկություն
    {'pattern': r'.*',
     'threat_level': 0, 'category': 'Տեղեկություն', 'color': '#00ff00'}
]

# Կարևոր ծառայություններ
CRITICAL_SERVICES = ['ssh', 'firewall', 'iptables', 'fail2ban', 'auditd', 'ids', 'ips']

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="hy">
<head>
    <meta charset="UTF-8">
    <title>Kali Լոգեր - Վտանգավորության Անալիզ</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { 
            background: linear-gradient(135deg, #0f0c29, #302b63, #24243e);
            color: white;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            min-height: 100vh;
            padding: 20px;
        }
        
        .header {
            text-align: center;
            padding: 30px;
            background: rgba(0, 0, 0, 0.7);
            border-radius: 15px;
            margin-bottom: 30px;
            border: 2px solid #00ff00;
        }
        
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }
        
        .stat-card {
            background: rgba(0, 0, 0, 0.6);
            padding: 20px;
            border-radius: 10px;
            border-left: 5px solid;
            cursor: pointer;
            transition: transform 0.3s;
        }
        
        .stat-card:hover {
            transform: translateY(-5px);
        }
        
        .date-filters {
            display: flex;
            gap: 10px;
            margin-bottom: 15px;
            flex-wrap: wrap;
            background: rgba(0, 0, 0, 0.4);
            padding: 15px;
            border-radius: 10px;
        }
        
        .date-filter-btn {
            padding: 8px 15px;
            background: rgba(255, 255, 255, 0.1);
            border: 1px solid #444;
            color: white;
            border-radius: 5px;
            cursor: pointer;
            transition: all 0.3s;
        }
        
        .date-filter-btn:hover {
            background: rgba(255, 255, 255, 0.2);
        }
        
        .date-filter-btn.active {
            background: #0066cc;
            color: white;
            border-color: #0066cc;
        }
        
        .filters {
            display: flex;
            gap: 10px;
            margin-bottom: 20px;
            flex-wrap: wrap;
        }
        
        .filter-btn {
            padding: 10px 20px;
            background: rgba(255, 255, 255, 0.1);
            border: 1px solid #444;
            color: white;
            border-radius: 5px;
            cursor: pointer;
            transition: all 0.3s;
        }
        
        .filter-btn:hover {
            background: rgba(255, 255, 255, 0.2);
        }
        
        .filter-btn.active {
            background: #00ff00;
            color: black;
            border-color: #00ff00;
            box-shadow: 0 0 10px #00ff00;
        }
        
        .logs-container {
            display: grid;
            grid-template-columns: 1fr;
            gap: 20px;
        }
        
        .log-table {
            width: 100%;
            border-collapse: collapse;
            background: rgba(0, 0, 0, 0.7);
            border-radius: 10px;
            overflow: hidden;
        }
        
        .log-table th {
            background: rgba(0, 100, 0, 0.7);
            padding: 15px;
            text-align: left;
            color: #00ff00;
        }
        
        .log-table td {
            padding: 12px 15px;
            border-bottom: 1px solid #333;
        }
        
        .log-table tr:hover {
            background: rgba(255, 255, 255, 0.1);
        }
        
        .threat-badge {
            display: inline-block;
            padding: 3px 10px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: bold;
            text-align: center;
            min-width: 60px;
        }
        
        .critical { background: #ff0000; color: white; }
        .high { background: #ff6600; color: white; }
        .medium { background: #ffcc00; color: black; }
        .low { background: #00cc00; color: white; }
        .info { background: #0066cc; color: white; }
        
        .controls {
            display: flex;
            gap: 15px;
            margin-top: 20px;
            align-items: center;
        }
        
        .control-btn {
            padding: 12px 25px;
            border: none;
            border-radius: 5px;
            cursor: pointer;
            font-weight: bold;
            transition: all 0.3s;
        }
        
        .btn-export { background: #0066cc; color: white; }
        .btn-refresh { background: #00cc00; color: white; }
        
        .service-tag {
            background: rgba(0, 100, 200, 0.5);
            padding: 2px 8px;
            border-radius: 10px;
            font-size: 12px;
            margin-right: 5px;
        }
        
        .critical-service {
            background: rgba(255, 0, 0, 0.3);
            border: 1px solid #ff0000;
        }
        
        #loading {
            text-align: center;
            padding: 40px;
            font-size: 18px;
            color: #00ff00;
        }
        
        .threat-level-display {
            font-size: 48px;
            font-weight: bold;
            margin: 20px 0;
            text-shadow: 0 0 10px currentColor;
        }
        
        .auto-refresh-toggle {
            display: flex;
            align-items: center;
            gap: 10px;
            margin-left: auto;
        }
        
        .toggle-switch {
            position: relative;
            display: inline-block;
            width: 60px;
            height: 30px;
        }
        
        .toggle-switch input {
            opacity: 0;
            width: 0;
            height: 0;
        }
        
        .toggle-slider {
            position: absolute;
            cursor: pointer;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background-color: #ccc;
            transition: .4s;
            border-radius: 34px;
        }
        
        .toggle-slider:before {
            position: absolute;
            content: "";
            height: 22px;
            width: 22px;
            left: 4px;
            bottom: 4px;
            background-color: white;
            transition: .4s;
            border-radius: 50%;
        }
        
        input:checked + .toggle-slider {
            background-color: #00cc00;
        }
        
        input:checked + .toggle-slider:before {
            transform: translateX(30px);
        }
        
        .refresh-info {
            color: #aaa;
            font-size: 14px;
        }
        
        #errorMessage {
            display: none;
            background: rgba(255, 0, 0, 0.2);
            border: 1px solid #ff0000;
            color: #ff6666;
            padding: 15px;
            border-radius: 5px;
            margin-bottom: 20px;
        }
        
        .test-buttons {
            display: flex;
            gap: 10px;
            margin-top: 10px;
        }
        
        .test-btn {
            padding: 8px 15px;
            background: rgba(255, 255, 255, 0.1);
            border: 1px solid #444;
            color: white;
            border-radius: 5px;
            cursor: pointer;
            font-size: 12px;
        }
        
        .test-btn:hover {
            background: rgba(255, 255, 255, 0.2);
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>🐲 KALI ԼՈԳԵՐԻ ՎՏԱՆԳԱՎՈՐՈՒԹՅԱՆ ԱՆԱԼԻԶ</h1>
        <p>Լոգերի դասակարգում ըստ վտանգավորության աստիճանի (1-10)</p>
        
        <div class="threat-level-display" id="avgThreatLevel">0.0</div>
        <div id="threatStatus">Համակարգը անվտանգ է</div>
    </div>
    
    <div id="errorMessage">
        <strong>Սխալ:</strong> <span id="errorText">Լոգերը չեն բեռնվել</span>
        <div class="test-buttons">
            <button class="test-btn" onclick="testJournalctl()">Ստուգել journalctl</button>
            <button class="test-btn" onclick="loadTestData()">Բեռնել փորձնական տվյալներ</button>
            <button class="test-btn" onclick="checkConnection()">Ստուգել կապը</button>
        </div>
    </div>
    
    <div class="stats-grid">
        <div class="stat-card" style="border-color: #ff0000;" onclick="setFilter('critical')">
            <h3>🔴 Կրիտիկական</h3>
            <div id="criticalCount" class="stat-value">0</div>
            <div class="stat-desc">Վտանգի մակարդակ 8-10</div>
        </div>
        <div class="stat-card" style="border-color: #ff9900;" onclick="setFilter('high')">
            <h3>🟠 Բարձր ռիսկ</h3>
            <div id="highCount" class="stat-value">0</div>
            <div class="stat-desc">Վտանգի մակարդակ 5-7</div>
        </div>
        <div class="stat-card" style="border-color: #ffff00;" onclick="setFilter('medium')">
            <h3>🟡 Միջին ռիսկ</h3>
            <div id="mediumCount" class="stat-value">0</div>
            <div class="stat-desc">Վտանգի մակարդակ 2-4</div>
        </div>
        <div class="stat-card" style="border-color: #00ff00;" onclick="setFilter('low')">
            <h3>🟢 Ցածր ռիսկ</h3>
            <div id="lowCount" class="stat-value">0</div>
            <div class="stat-desc">Վտանգի մակարդակ 0-1</div>
        </div>
    </div>
    
    <div class="filters">
        <button class="filter-btn active" onclick="setFilter('all')" id="filterAll">Բոլորը</button>
        <button class="filter-btn" onclick="setFilter('critical')" id="filterCritical">🔴 Կրիտիկական</button>
        <button class="filter-btn" onclick="setFilter('high')" id="filterHigh">🟠 Բարձր</button>
        <button class="filter-btn" onclick="setFilter('medium')" id="filterMedium">🟡 Միջին</button>
        <button class="filter-btn" onclick="setFilter('low')" id="filterLow">🟢 Ցածր</button>
        <button class="filter-btn" onclick="setFilter('ssh')" id="filterSSH">🛡️ SSH</button>
        <div style="margin-left: auto; display: flex; align-items: center; gap: 10px;">
            <span>Դասավորել՝</span>
            <select id="sortBy" onchange="applyCurrentFilter()" style="padding: 10px; background: black; color: white; border: 1px solid #444;">
                <option value="threat_desc">Վտանգավորությամբ (բարձր→ցածր)</option>
                <option value="time_desc">Ժամանակով (նոր→հին)</option>
                <option value="time_asc">Ժամանակով (հին→նոր)</option>
                <option value="service_asc">Ծառայությամբ (A→Z)</option>
            </select>
        </div>
    </div>
    
    <div class="logs-container">
        <div id="loading">Լոգերը բեռնվում են...</div>
        <table class="log-table" style="display: none;" id="logTable">
            <thead>
                <tr>
                    <th width="80">Վտանգ</th>
                    <th width="100">Ժամանակ</th>
                    <th width="150">Ծառայություն</th>
                    <th width="100">Կատեգորիա</th>
                    <th>Հաղորդագրություն</th>
                </tr>
            </thead>
            <tbody id="logTableBody">
                <!-- Լոգերը կցուցադրվեն այստեղ -->
            </tbody>
        </table>
    </div>
    
    <div class="controls">
        <button class="control-btn btn-refresh" onclick="manualRefresh()">🔄 Թարմացնել</button>
        <button class="control-btn btn-export" onclick="exportLogs()">📊 Export JSON</button>
        
        <div class="auto-refresh-toggle">
            <span class="refresh-info">Ավտոմատ թարմացում՝</span>
            <label class="toggle-switch">
                <input type="checkbox" id="autoRefreshToggle" checked>
                <span class="toggle-slider"></span>
            </label>
            <select id="refreshInterval" style="padding: 8px; background: black; color: white; border: 1px solid #444;">
                <option value="5000">5 վայրկյան</option>
                <option value="10000">10 վայրկյան</option>
                <option value="30000">30 վայրկյան</option>
            </select>
        </div>
        
        <div style="color: #aaa; margin-left: auto;">
            Թարմացվել է՝ <span id="lastUpdate">--:--:--</span>
            <br>
            Ցուցադրվում է՝ <span id="logCount">0</span> լոգ
        </div>
    </div>
    
    <script>
        let allLogs = [];
        let filteredLogs = [];
        let currentFilter = 'all';
        let autoRefresh = true;
        let refreshInterval = 5000;
        let refreshTimer = null;
        
        // Զտիչի կարգավորում
        function setFilter(filter) {
            currentFilter = filter;
            
            document.querySelectorAll('.filter-btn').forEach(btn => {
                btn.classList.remove('active');
            });
            
            const btnId = `filter${filter.charAt(0).toUpperCase() + filter.slice(1)}`;
            const btn = document.getElementById(btnId);
            if (btn) btn.classList.add('active');
            
            applyCurrentFilter();
        }
        
        function applyCurrentFilter() {
            if (currentFilter === 'all') {
                filteredLogs = [...allLogs];
            } else {
                filteredLogs = allLogs.filter(log => {
                    if (currentFilter === 'critical') return log.threat_level >= 8;
                    if (currentFilter === 'high') return log.threat_level >= 5 && log.threat_level < 8;
                    if (currentFilter === 'medium') return log.threat_level >= 2 && log.threat_level < 5;
                    if (currentFilter === 'low') return log.threat_level < 2;
                    if (currentFilter === 'ssh') return log.service.toLowerCase().includes('ssh');
                    return true;
                });
            }
            
            // Կիրառել դասավորությունը
            applySorting();
            
            // Թարմացնել աղյուսակը
            updateLogTable();
            
            // Թարմացնել վիճակագրությունը
            updateStats();
            
            document.getElementById('logCount').textContent = filteredLogs.length;
        }
        
        function applySorting() {
            const sortOption = document.getElementById('sortBy').value;
            const [field, direction] = sortOption.split('_');
            
            filteredLogs.sort((a, b) => {
                let valA, valB;
                
                switch(field) {
                    case 'threat':
                        valA = a.threat_level;
                        valB = b.threat_level;
                        break;
                    case 'time':
                        valA = a.timestamp;
                        valB = b.timestamp;
                        break;
                    case 'service':
                        valA = a.service.toLowerCase();
                        valB = b.service.toLowerCase();
                        break;
                    default:
                        return 0;
                }
                
                if (valA < valB) return direction === 'asc' ? -1 : 1;
                if (valA > valB) return direction === 'asc' ? 1 : -1;
                return 0;
            });
        }
        
        function getThreatClass(level) {
            if (level >= 8) return 'critical';
            if (level >= 5) return 'high';
            if (level >= 2) return 'medium';
            return 'low';
        }
        
        function updateLogTable() {
            const tbody = document.getElementById('logTableBody');
            tbody.innerHTML = '';
            
            if (filteredLogs.length === 0) {
                tbody.innerHTML = '<tr><td colspan="5" style="text-align: center; padding: 40px;">Լոգեր չեն գտնվել</td></tr>';
                document.getElementById('loading').style.display = 'none';
                document.getElementById('logTable').style.display = 'table';
                return;
            }
            
            filteredLogs.forEach(log => {
                const row = document.createElement('tr');
                
                const threatClass = getThreatClass(log.threat_level);
                
                let serviceClass = '';
                if (log.is_critical_service) {
                    serviceClass = 'critical-service';
                }
                
                row.innerHTML = `
                    <td>
                        <div class="threat-badge ${threatClass}" title="Վտանգի մակարդակ: ${log.threat_level}/10">
                            ${log.threat_level}/10
                        </div>
                    </td>
                    <td>${log.timestamp}</td>
                    <td>
                        <span class="service-tag ${serviceClass}" title="Ծառայություն: ${log.service}">
                            ${log.service}
                        </span>
                    </td>
                    <td>${log.category}</td>
                    <td style="color: ${log.color}">${log.message}</td>
                `;
                
                tbody.appendChild(row);
            });
            
            document.getElementById('loading').style.display = 'none';
            document.getElementById('logTable').style.display = 'table';
        }
        
        function updateStats() {
            let critical = 0, high = 0, medium = 0, low = 0;
            let totalThreat = 0;
            
            allLogs.forEach(log => {
                totalThreat += log.threat_level;
                if (log.threat_level >= 8) critical++;
                else if (log.threat_level >= 5) high++;
                else if (log.threat_level >= 2) medium++;
                else low++;
            });
            
            document.getElementById('criticalCount').textContent = critical;
            document.getElementById('highCount').textContent = high;
            document.getElementById('mediumCount').textContent = medium;
            document.getElementById('lowCount').textContent = low;
            
            const avgThreat = allLogs.length > 0 ? totalThreat / allLogs.length : 0;
            const threatDisplay = document.getElementById('avgThreatLevel');
            threatDisplay.textContent = avgThreat.toFixed(1);
            
            if (avgThreat >= 8) {
                threatDisplay.style.color = '#ff0000';
                document.getElementById('threatStatus').textContent = '🚨 ԿՐԻՏԻԿԱԿԱՆ ՎՏԱՆԳ';
                document.getElementById('threatStatus').style.color = '#ff0000';
            } else if (avgThreat >= 5) {
                threatDisplay.style.color = '#ff9900';
                document.getElementById('threatStatus').textContent = '⚠️ ԲԱՐՁՐ ՎՏԱՆԳ';
                document.getElementById('threatStatus').style.color = '#ff9900';
            } else if (avgThreat >= 2) {
                threatDisplay.style.color = '#ffff00';
                document.getElementById('threatStatus').textContent = '📊 ՄԻՋԻՆ ՎՏԱՆԳ';
                document.getElementById('threatStatus').style.color = '#ffff00';
            } else {
                threatDisplay.style.color = '#00ff00';
                document.getElementById('threatStatus').textContent = '✅ Համակարգը անվտանգ է';
                document.getElementById('threatStatus').style.color = '#00ff00';
            }
            
            document.getElementById('lastUpdate').textContent = new Date().toLocaleTimeString('hy-AM');
        }
        
        function showError(message) {
            document.getElementById('errorText').textContent = message;
            document.getElementById('errorMessage').style.display = 'block';
        }
        
        function hideError() {
            document.getElementById('errorMessage').style.display = 'none';
        }
        
        function exportLogs() {
            const dataStr = JSON.stringify(allLogs, null, 2);
            const dataBlob = new Blob([dataStr], {type: 'application/json'});
            const url = URL.createObjectURL(dataBlob);
            const link = document.createElement('a');
            link.href = url;
            link.download = `threat_logs_${new Date().toISOString()}.json`;
            link.click();
        }
        
        function manualRefresh() {
            clearTimeout(refreshTimer);
            fetchLogs();
        }
        
        function testJournalctl() {
            fetch('/api/test_journalctl')
                .then(response => response.json())
                .then(data => {
                    alert(`Journalctl ստատուս: ${data.status}\n${data.message}`);
                })
                .catch(error => {
                    alert(`Սխալ: ${error}`);
                });
        }
        
        function loadTestData() {
            fetch('/api/test_logs')
                .then(response => response.json())
                .then(data => {
                    allLogs = data;
                    applyCurrentFilter();
                    hideError();
                    alert('Փորձնական տվյալները բեռնված են։ ' + data.length + ' լոգ։');
                })
                .catch(error => {
                    alert(`Սխալ փորձնական տվյալներ բեռնելիս: ${error}`);
                });
        }
        
        function checkConnection() {
            fetch('/api/health')
                .then(response => response.json())
                .then(data => {
                    alert(`Սերվերը աշխատում է։\nStatus: ${data.status}\nժամանակ: ${data.timestamp}`);
                })
                .catch(error => {
                    alert(`Սերվերի կապի սխալ: ${error}`);
                });
        }
        
        function fetchLogs() {
            if (!autoRefresh) return;
            
            fetch('/api/logs')
                .then(response => {
                    if (!response.ok) {
                        throw new Error(`HTTP ${response.status}`);
                    }
                    return response.json();
                })
                .then(data => {
                    allLogs = data;
                    applyCurrentFilter();
                    hideError();
                    
                    if (data.length === 0) {
                        showError('Լոգեր չեն գտնվել։ journalctl-ը կարող է դատարկ լինել։');
                    }
                })
                .catch(error => {
                    console.error('Error fetching logs:', error);
                    showError(`Լոգեր բեռնելիս սխալ: ${error.message}`);
                    document.getElementById('loading').innerHTML = 'Սխալ։ Խնդրում ենք ստուգել սերվերի կապը։';
                })
                .finally(() => {
                    if (autoRefresh) {
                        refreshTimer = setTimeout(fetchLogs, refreshInterval);
                    }
                });
        }
        
        // Սկզբնական կարգավորումներ
        window.onload = function() {
            document.getElementById('autoRefreshToggle').addEventListener('change', function() {
                autoRefresh = this.checked;
                if (autoRefresh) {
                    fetchLogs();
                } else {
                    clearTimeout(refreshTimer);
                }
            });
            
            document.getElementById('refreshInterval').addEventListener('change', function() {
                refreshInterval = parseInt(this.value);
                if (autoRefresh) {
                    clearTimeout(refreshTimer);
                    fetchLogs();
                }
            });
            
            // Սկզբնական բեռնում
            fetchLogs();
        };
    </script>
</body>
</html>
'''

def analyze_threat_level(message, service):
    """Վերլուծել լոգի վտանգավորության աստիճանը"""
    message_lower = message.lower()
    service_lower = service.lower()
    
    max_threat = 0
    category = 'Տեղեկություն'
    color = '#00ff00'
    
    # Ստուգել բոլոր վտանգի նախշերը
    for pattern_info in THREAT_PATTERNS:
        if re.search(pattern_info['pattern'], message_lower):
            if pattern_info['threat_level'] > max_threat:
                max_threat = pattern_info['threat_level']
                category = pattern_info['category']
                color = pattern_info['color']
    
    # Ավելացնել բոնուս միավորներ կրիտիկական ծառայությունների համար
    is_critical_service = any(critical in service_lower for critical in CRITICAL_SERVICES)
    if is_critical_service and max_threat > 0:
        max_threat = min(10, max_threat + 1)
    
    return {
        'threat_level': max_threat,
        'category': category,
        'color': color,
        'is_critical_service': is_critical_service
    }

def get_simple_logs(count=50):
    """Journalctl-ից լոգեր ստանալ պարզ եղանակով"""
    try:
        # Փորձել ստանալ լոգերը տեքստային ֆորմատով
        result = subprocess.run(
            ['journalctl', '--no-pager', '-n', str(count)],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        if result.returncode != 0:
            print(f"Journalctl error: {result.stderr}")
            return []
        
        logs = []
        lines = result.stdout.strip().split('\n')
        
        current_date = datetime.now().strftime('%Y-%m-%d')
        
        for line in lines:
            if not line.strip():
                continue
            
            # Պարզ վերլուծություն journalctl տեքստի համար
            # Օրինակ: Dec 31 23:59:59 hostname service[1234]: message
            try:
                # Բաժանել տողը մասերի
                parts = line.split(maxsplit=5)
                if len(parts) < 6:
                    continue
                
                # Հանել ժամանակը (ման ամսաթիվ ժամ:րոպե:վայրկյան)
                month_day = f"{parts[0]} {parts[1]}"
                time_part = parts[2]
                
                # Գտնել ծառայության անունը (մինչև [ կամ :)
                rest = parts[5]
                service = "system"
                message = rest
                
                # Փորձել գտնել ծառայության անունը
                if '[' in rest:
                    service_part = rest.split('[')[0].strip()
                    if ':' in service_part:
                        service = service_part.split(':')[0]
                    else:
                        service = service_part
                elif ':' in rest:
                    service = rest.split(':')[0].strip()
                
                # Վտանգավորության վերլուծություն
                threat_info = analyze_threat_level(message, service)
                
                # Ստեղծել լոգի օբյեկտը
                log_data = {
                    'timestamp': f"{month_day} {time_part}",
                    'service': service[:30],
                    'message': message[:150],
                    'threat_level': threat_info['threat_level'],
                    'category': threat_info['category'],
                    'color': threat_info['color'],
                    'is_critical_service': threat_info['is_critical_service'],
                    'full_date': current_date
                }
                
                logs.append(log_data)
                
            except Exception as e:
                print(f"Error parsing log line: {e}")
                continue
        
        # Դասավորել ըստ վտանգավորության
        logs.sort(key=lambda x: x['threat_level'], reverse=True)
        
        return logs
        
    except subprocess.TimeoutExpired:
        print("Journalctl timeout")
        return []
    except Exception as e:
        print(f"Journalctl error: {e}")
        return []

def get_test_logs():
    """Փորձնական լոգեր ստեղծել"""
    test_logs = []
    current_time = datetime.now()
    
    # Փորձնական լոգերի օրինակներ
    test_data = [
        {
            'message': 'Failed password for root from 192.168.1.100 port 22 ssh2',
            'service': 'sshd',
            'threat': 10
        },
        {
            'message': 'Connection closed by 192.168.1.100 port 22 [preauth]',
            'service': 'sshd',
            'threat': 7
        },
        {
            'message': 'kernel: [12345.67890] Firewall: DROP IN=eth0 OUT= MAC=...',
            'service': 'kernel',
            'threat': 8
        },
        {
            'message': 'systemd[1]: Starting Network Manager...',
            'service': 'systemd',
            'threat': 0
        },
        {
            'message': 'dbus-daemon[1234]: [system] Successfully activated service',
            'service': 'dbus',
            'threat': 0
        },
        {
            'message': 'ERROR: Database connection failed',
            'service': 'postgresql',
            'threat': 4
        },
        {
            'message': 'WARNING: High memory usage detected',
            'service': 'systemd-memory',
            'threat': 3
        },
        {
            'message': 'Permission denied for user kali',
            'service': 'sudo',
            'threat': 6
        }
    ]
    
    for i, test in enumerate(test_data):
        time_offset = timedelta(minutes=i*5)
        log_time = current_time - time_offset
        
        threat_info = analyze_threat_level(test['message'], test['service'])
        
        log_data = {
            'timestamp': log_time.strftime('%b %d %H:%M:%S'),
            'service': test['service'],
            'message': test['message'],
            'threat_level': threat_info['threat_level'],
            'category': threat_info['category'],
            'color': threat_info['color'],
            'is_critical_service': threat_info['is_critical_service'],
            'full_date': log_time.date().isoformat()
        }
        
        test_logs.append(log_data)
    
    return test_logs

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/api/logs')
def api_logs():
    logs = get_simple_logs(30)
    if not logs:
        # Եթե լոգեր չկան, վերադարձնել փորձնական լոգեր
        logs = get_test_logs()
    return jsonify(logs)

@app.route('/api/test_logs')
def test_logs():
    return jsonify(get_test_logs())

@app.route('/api/test_journalctl')
def test_journalctl():
    """Ստուգել journalctl հասանելիությունը"""
    try:
        result = subprocess.run(
            ['journalctl', '--no-pager', '-n', '1'],
            capture_output=True,
            text=True,
            timeout=5
        )
        
        if result.returncode == 0:
            return jsonify({
                'status': 'success',
                'message': f'journalctl աշխատում է։ Վերջին լոգի երկարությունը: {len(result.stdout)} նիշ'
            })
        else:
            return jsonify({
                'status': 'error',
                'message': f'journalctl error: {result.stderr[:100]}'
            })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'Exception: {str(e)}'
        })

@app.route('/api/health')
def health_check():
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'service': 'Kali Log Analyzer'
    })

@app.route('/api/debug')
def debug_info():
    """Դեբագի տեղեկություն"""
    info = {
        'python_version': os.sys.version,
        'current_dir': os.getcwd(),
        'journalctl_test': 'testing...'
    }
    
    try:
        result = subprocess.run(['which', 'journalctl'], capture_output=True, text=True)
        info['journalctl_path'] = result.stdout.strip() if result.stdout else 'not found'
    except:
        info['journalctl_path'] = 'error'
    
    return jsonify(info)

def monitor_logs():
    """Լոգերի ֆոնային մոնիտորինգ"""
    print("🔍 Լոգերի մոնիտորինգը սկսված է...")
    print("="*60)
    
    while True:
        try:
            logs = get_simple_logs(5)
            
            if logs:
                critical_logs = [log for log in logs if log['threat_level'] >= 8]
                high_logs = [log for log in logs if 5 <= log['threat_level'] < 8]
                
                if critical_logs:
                    print(f"\n🚨 ԿՐԻՏԻԿԱԿԱՆ ԼՈԳԵՐ ({len(critical_logs)}) 🚨")
                    for log in critical_logs[:2]:
                        print(f"   🔥 [{log['timestamp']}] {log['service']}")
                        print(f"      {log['message']}")
                        print(f"      Վտանգի մակարդակ: {log['threat_level']}/10")
                        print()
                
                elif high_logs:
                    print(f"\n⚠️  ԲԱՐՁՐ ՎՏԱՆԳԻ ԼՈԳԵՐ ({len(high_logs)})")
                    for log in high_logs[:2]:
                        print(f"   ⚠️  [{log['timestamp']}] {log['service']}: {log['message'][:60]}...")
            
            time.sleep(10)
            
        except Exception as e:
            print(f"Մոնիտորինգի սխալ: {e}")
            time.sleep(10)

if __name__ == '__main__':
    # Սկսել ֆոնային մոնիտորինգը
    monitor_thread = threading.Thread(target=monitor_logs, daemon=True)
    monitor_thread.start()
    
    print("🌐 Վեբ սերվերը սկսվում է...")
    print("🔗 Բացեք բրաուզերը՝ http://127.0.0.1:5000")
    print("📊 Լոգերը կդասավորվեն ըստ վտանգավորության աստիճանի")
    print("🛠️  Նոր հատկություն՝ Դեբագի գործիքներ")
    print("🎨 Գույները՝ 🔴 Կրիտիկական | 🟠 Բարձր | 🟡 Միջին | 🟢 Ցածր")
    print("⚙️  Ավտոմատ թարմացում՝ ON (կարող եք անջատել)")
    print("⚠️  Եթե լոգեր չեն բեռնվում, օգտագործեք փորձնական տվյալներ կոճակը")
    print("📋 Սեղմեք 'Ստուգել journalctl' կոճակը խնդիրը տեսնելու համար")
    print("⏰ Ctrl+C դադարեցնելու համար\n")
    
    try:
        app.run(host='127.0.0.1', port=5000, debug=False, threaded=True)
    except OSError as e:
        if "Address already in use" in str(e):
            print(f"❌ Port 5000-ը զբաղված է։ Փորձեք այլ port՝")
            print("   python3 working_log_analyzer.py --port 5001")
        else:
            raise e