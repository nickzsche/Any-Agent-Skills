create table parent (id int primary key);
create table child (pid int references parent (id));   -- no index on pid
insert into parent select generate_series(1, 2000);
insert into child select 301 + g % 1700 from generate_series(1, 50000) g;
analyze;
explain (analyze, buffers, format json) delete from parent where id <= 300;
