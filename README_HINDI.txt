Nidhi Creative art classes — Admin-managed Website
================================================
Updated files:
- app.py
- templates/index.html
- templates/admin.html
- static/style.css

Copy these files to the matching locations in your existing project.
IMPORTANT: Do NOT delete or replace artbloom.db, static/images, static/videos,
or your original paintings (painting1.png, cg_art.jpg, painting2.png).
Back up the existing project and database before changing anything.

The new database tables (site_settings and gallery) are created when
setup_database() runs. Existing courses and achievements are retained.
The first run adds the existing 3 static gallery paintings as editable items.

Admin login: https://YOUR_DOMAIN/admin
Use your existing ARTBLOOM_ADMIN_PASSWORD and ARTBLOOM_SECRET_KEY environment
variables. Do not share those values or put them into HTML files.

In admin:
1) 'Edit Website Text, About & Contact' saves hero tagline, main heading,
   About text, gallery and achievement headings/descriptions, and contacts.
2) 'Add Art Gallery Photo / Video' uploads artwork.
3) 'Manage Art Gallery' edits and deletes individual gallery items.
4) Existing Courses and Achievements management still works.

After replacing the four files on PythonAnywhere, reload your web app
in the Web tab. Ensure your WSGI startup invokes setup_database(), like
in your earlier configuration. Check the website and /admin.

Uploads: images JPG/PNG/WEBP; videos MP4/WEBM up to 30 MB.
Total request limit is 35 MB. Hosting provider restrictions may also apply.

To fully test on your server, check login, new site settings save,
gallery add/edit/delete, course management and achievements upload.
