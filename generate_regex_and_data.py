from argparse import RawTextHelpFormatter, ArgumentParser
import os
import pwd
import subprocess
import json
import sys
from datetime import datetime, timezone, timedelta

# Retrieve data as json
def get_user_jobs(username, starttime, endtime):
    proc = subprocess.Popen('sacct --json -u %s --start %s --end %s' % (username, starttime, endtime), shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out, err = proc.communicate()
    output = out.decode('utf-8')
    data = json.loads(output)
    return data

# Build the correct dictionary
def construct_dict(data):
    job_list = {}
    for job in data['jobs']:

        # Convert timestamp
        unix_time = job['time']['start']
        msia_tz = timezone(timedelta(hours=8))
        job_dt = datetime.fromtimestamp(unix_time, msia_tz).strftime("%Y%m%dT%H:%M:%S")

        # Retrieve billing
        for tres in job['tres']['allocated']:
            if tres['type'] == "billing":
                alloctres = tres['count']

        # Calculate billing
        true_billing = round((alloctres / 60 * job['time']['elapsed'] / 525600), 2)

        # Build dictionary
        job_list[job['job_id']] = {
            'partition': job['partition'],
            'elapsed': job['time']['elapsed'],
            'start': job_dt,
            'billing': true_billing,
        }

    return job_list

# Return the total
def get_total_number_of_jobs(data):
    max = len(data['jobs'])
    return max

# Return top 10 jobs
def get_top_10_jobs(data):
    top10 = sorted(data.items(), key=lambda x: x[1]['billing'], reverse=True)[:10]
    return top10

# Return Grafana regex
def grafana_query(data):
    job_ids = []
    for job in data:
        job_ids.append(str(job[0]))
    regex = "(" + "|".join(job_ids) + ")"
    return regex

# Validate the input user
def validate_username(username):
    # Return boolean on validation
    try:
        pwd.getpwnam(username)
        return True
    except KeyError:
        return False

# print top 10 jobs
def print_top_10_jobs(username, top_10_jobs):
    print("Top 10 jobs of '%s' is as following table:\n"%username)
    print("jobid,partition,start,elapsed,billing")
    for job in top_10_jobs:
        part = job[1]['partition']
        start = job[1]['start']
        elapsed = job[1]['elapsed']
        billing = job[1]['billing']
        print(job[0],",",part,",",start,",",elapsed,",",billing, sep='')
    subtotal = round(sum_top_10_spending(top_10_jobs), 2)
    print("Subtotal: %s\n"%subtotal)

# Get sum of top 10 jobs spending
def sum_top_10_spending(top_10_jobs):
    sum = float()
    for job in top_10_jobs:
        sum += job[1]['billing']
    return sum

# Print regex
def print_grafana_regex(regex):
    print("Use the following regex to replace '$jobid' in Grafana Dashboard:")
    print("%s\n"%regex)

# Print total number of job to timeframe
def print_max_number_of_job(max):
    print("Total number of jobs: %s\n"%max)

# Print start time and end time
def print_start_and_end_time(starttime, endtime):
    print("Start time: %s    End time: %s\n"%(starttime,endtime))

# Validate date format
def validate_date_format(date):
    date_format="%Y-%m-%d"
    try:
        datetime.strptime(date, date_format)
        return True
    except ValueError:
        return False

if __name__ == "__main__":
    # Setup Argparser
    parser = ArgumentParser(description='List top 10 jobs with most spending for particular user.', formatter_class=RawTextHelpFormatter)
    parser.add_argument("-u", "--username", help="Username to check the top 10 jobs.", type=str, metavar="username")
    parser.add_argument("-s", "--start", help="Starting time frame.", type=str, metavar="YYYY-MM-DD")
    parser.add_argument("-e", "--end", help="Ending time frame.", type=str, metavar="YYYY-MM-DD")
    args = parser.parse_args()

    # Set start time to cluster establish time if no input
    if not args.start:
        start_time = "2025-07-01"
    else:
        if validate_date_format(args.start):
            start_time = args.start
        else:
            print("Wrong date format! The format must be YYYY-MM-DD!")
            sys.exit()

    # Set end time to current date if no input
    if not args.end:
        end_time = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")
    else:
        if validate_date_format(args.end):
            end_time = args.end
        else:
            print("Wrong date format! The format must be YYYY-MM-DD!")
            sys.exit()

    # Start the function
    if args.username:
        # Validate if the user exists
        if validate_username(args.username):
            # Initialize the variables
            raw_job_list = get_user_jobs(args.username, start_time, end_time)
            total_num_job = get_total_number_of_jobs(raw_job_list)
            job_dict = construct_dict(raw_job_list)
            top_10_jobs = get_top_10_jobs(job_dict)
            regex = grafana_query(top_10_jobs)

            # Print formats
            print_start_and_end_time(start_time, end_time)
            print_max_number_of_job(total_num_job)
            print_top_10_jobs(args.username, top_10_jobs)
            print_grafana_regex(regex)
        else:
            print("The username does not exists! Please make sure the user exists.")
    else:
        parser.print_help()
